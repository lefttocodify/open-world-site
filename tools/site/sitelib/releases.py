"""Find the newest audit of each place among the public releases, and fetch it.

The audits repository publishes each run as a release, tagged with the place, the
day and the number of the run, such as `ES-2027-01-04-12`. This reads the public
feed of its releases, takes for each place the one with the highest run number,
and downloads two files of it. The feed also lists tags that have no release, as
while a run goes on and after one that failed, and those are passed over. It sends
no credential, so the job that builds the site still holds no secret.

The third file of a release, `complexity.json`, is not read: no page shows it.

A release is refused, and with it the whole fetch, when a file is not there, is
over the size, breaks its contract or disagrees with the other. `health.py` says
how they are held to each other. The folder is written beside where it is wanted
and moved there at the end, so it exists only when every audit in it is whole.
"""

from __future__ import annotations

import http.client
import json
import re
import shutil
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET  # the feed is refused below when it declares a DTD
from http.client import HTTPMessage
from pathlib import Path
from typing import IO

from sitelib import health
from sitelib.fetch import AGENT, NOT_FOUND, OK, SECURE, TIMEOUT, Answer, FetchError, Get

HOST = "https://github.com"
FILES_FROM = ".githubusercontent.com"
"""Where GitHub sends a reader for the file of a release: a host under this name."""
ENTRY = "{http://www.w3.org/2005/Atom}entry"
LINK = "{http://www.w3.org/2005/Atom}link"
IN_LINK = re.compile(r"/releases/tag/(.+)$")
PAGES = 200
"""The most pages of the feed that are read: with ten releases on each, two thousand."""
FEED_BYTES = 5 * 1024 * 1024
MOST_BYTES = {health.SUMMARY: 1024 * 1024, health.FINDINGS: 200 * 1024 * 1024}
"""The most bytes of each file that are read. Spain's findings are about 30 MB."""


class OnlyToFiles(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only to the host that serves the files of releases, over https."""

    def redirect_request(  # noqa: PLR0913, PLR0917  (the signature is the standard library's)
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> urllib.request.Request | None:
        """Return the request to follow, or None, which makes the redirect the answer."""
        parts = urllib.parse.urlsplit(newurl)
        if parts.scheme != "https" or not (parts.hostname or "").endswith(FILES_FROM):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def get(url: str, most: int) -> Answer:
    """Ask for an address over the network, and read at most one byte more than `most`.

    Raises:
        FetchError: the address gave no answer.
    """
    if not url.startswith(SECURE):
        raise FetchError(f"{url} is not an {SECURE} address")
    opener = urllib.request.build_opener(OnlyToFiles)
    asked = urllib.request.Request(url, headers={"User-Agent": AGENT})  # noqa: S310  (https, above)
    try:
        with opener.open(asked, timeout=TIMEOUT) as reply:
            return Answer(reply.status, reply.read(most + 1))
    except urllib.error.HTTPError as error:
        return Answer(error.code, b"")
    except (OSError, http.client.HTTPException) as error:
        raise FetchError(f"{url} gave no answer: {error}") from error


def body(url: str, get: Get, most: int) -> str:
    """Return the text an address serves.

    Raises:
        FetchError: it does not answer with the status 200, or the text is over
            the size or is not UTF-8.
    """
    answer = get(url, most)
    if answer.status != OK:
        raise FetchError(f"{url} answered with the status {answer.status}")
    if len(answer.body) > most:
        raise FetchError(f"{url} is over {most} bytes, which is the most it may have")
    try:
        return answer.body.decode("utf-8")
    except UnicodeDecodeError as error:
        raise FetchError(f"{url} is not UTF-8: {error}") from error


def listed(where: str, feed: str) -> list[str]:
    """Return the tags one page of the feed lists, in its order.

    Raises:
        FetchError: the page is not a feed.
    """
    if "<!DOCTYPE" in feed or "<!ENTITY" in feed:
        raise FetchError(f"{where} is not a feed of releases")
    try:
        entries = ET.fromstring(feed).findall(ENTRY)  # noqa: S314  (no DTD, above)
    except ET.ParseError as error:
        raise FetchError(f"{where} is not a feed of releases: {error}") from error
    links = [link.get("href", "") for entry in entries for link in entry.findall(LINK)]
    return [urllib.parse.unquote(m[1]) for link in links if (m := IN_LINK.search(link))]


def file_of(repo: str, tag: health.Tag, name: str) -> str:
    """Return the address a file of a release is downloaded from."""
    return f"{HOST}/{repo}/releases/download/{urllib.parse.quote(tag.name, safe='')}/{name}"


def released(repo: str, tag: health.Tag, get: Get) -> bool:
    """Say whether a tag has a release, by whether the summary of its audit is there.

    Raises:
        FetchError: the address answers with neither the file nor the status 404.
    """
    where = file_of(repo, tag, health.SUMMARY)
    status = get(where, MOST_BYTES[health.SUMMARY]).status
    if status not in (OK, NOT_FOUND):
        raise FetchError(f"{where} answered with the status {status}")
    return status == OK


def tagged(repo: str, get: Get) -> dict[str, list[health.Tag]]:
    """Return the tags of audits that the feed lists, by place.

    The feed gives ten tags a page, so its pages are read to the end: a place
    that was audited long ago is on a later one. A tag of another form is no
    audit and is passed over, and so is an audit of the invented country.

    Raises:
        FetchError: the feed cannot be read, or does not end.
    """
    if not health.REPO.fullmatch(repo):
        raise FetchError(f"{repo!r} is not the name of a repository")
    feed = f"{HOST}/{repo}/releases.atom"
    seen: set[str] = set()
    found: dict[str, list[health.Tag]] = {}
    where = feed
    for _ in range(PAGES):
        names = [name for name in listed(where, body(where, get, FEED_BYTES)) if name not in seen]
        if not names:
            return dict(sorted(found.items()))
        seen.update(names)
        for tag in filter(None, map(health.read_tag, names)):
            if tag.place.split("/")[0] != health.INVENTED:
                found.setdefault(tag.place, []).append(tag)
        where = f"{feed}?after={urllib.parse.quote(names[-1], safe='')}"
    raise FetchError(f"{feed} has over {PAGES} pages")


def newest(repo: str, get: Get = get) -> dict[str, health.Tag]:
    """Return the newest audit of each place: of its tags with a release, the highest run.

    The audits repository tags a commit when a run starts, and the release comes
    when it ends, or never when it fails. A place none of whose tags has a
    release is not audited yet. The fetch and the question whether the live site
    is behind both take their audits from here, so they never disagree.

    Raises:
        FetchError: the feed cannot be read, or a tag's file gives another
            answer than that it is there or is not.
    """
    found = {}
    for place, tags in tagged(repo, get).items():
        for tag in sorted(tags, key=lambda tag: tag.run, reverse=True):
            if released(repo, tag, get):
                found[place] = tag
                break
    return found


def fetch(repo: str, out: Path, get: Get = get) -> dict[str, health.Audit]:
    """Fetch the newest audit of each place into `out`, which is absent or empty.

    Raises:
        FetchError: the feed or a file cannot be read, or an audit is refused.
            `out` is then as it was.
    """
    if out.exists() and any(out.iterdir()):
        raise FetchError(f"{out} is not empty")
    out.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f"{out.name}-", dir=out.parent))
    audits: dict[str, health.Audit] = {}
    try:
        for place, tag in newest(repo, get).items():
            texts = {
                name: body(file_of(repo, tag, name), get, most) for name, most in MOST_BYTES.items()
            }
            audits[place] = health.assembled(
                repo, tag.name, texts[health.SUMMARY], texts[health.FINDINGS]
            )
            folder = staging / place
            folder.mkdir(parents=True)
            for name, text in texts.items():
                (folder / name).write_bytes(text.encode("utf-8"))
            release = json.dumps({"repo": repo, "tag": tag.name}, indent=2) + "\n"
            (folder / health.RELEASE).write_text(release, encoding="utf-8")
    except health.AuditError as error:
        shutil.rmtree(staging)
        raise FetchError(str(error)) from error
    except BaseException:
        shutil.rmtree(staging)
        raise
    if out.exists():
        out.rmdir()
    staging.replace(out)
    return audits
