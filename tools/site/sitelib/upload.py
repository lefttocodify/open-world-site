"""Upload a built site to Cloudflare Pages, with the standard library only.

The job that holds the deploy token runs this and nothing else: no package is
installed and no other program is called. It sends the files of a folder that
another job built, and it builds nothing itself.

Cloudflare Pages takes a site in four steps, which are the steps its own tool
takes:

1. Ask the project for a short-lived upload token.
2. Ask which files Pages does not hold yet, by their keys, and send those.
3. Tell Pages that every key of the site is in use.
4. Create a deployment from a manifest, which maps each path to its key.

A file's key is the first 32 hexadecimal digits of the BLAKE3 hash of its
content in base64 followed by its extension. Pages accepts any key and serves
nothing for a wrong one, so after each deployment this reads files back from the
deployment's own address and compares them with what was sent. The site is
deployed to a branch that is not the production branch first, and to production
only when that reading back agrees.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sitelib import blake3

API = "https://api.cloudflare.com/client/v4"
AGENT = "site-deploy/1 (python-urllib)"
MOST_FILES = 20_000
"""How many files Cloudflare Pages takes for a site on its free plan."""
MOST_BYTES = 25 * 1024 * 1024
"""The largest file Cloudflare Pages takes: 25 MiB."""
BATCH_FILES = 500
BATCH_BYTES = 20 * 1024 * 1024
"""How much one request of step 2 carries at most. Cloudflare's own tool sends more."""
KEY_LENGTH = 32
CHECK_BRANCH = "check"
"""The branch the site is deployed to first, to be read back before production."""
SAMPLE = 12
"""How many files are read back from a deployment, besides the first page."""
TRIES = 8
WAIT = 5.0
REFUSED = (401, 403)
NOT_ALLOWED = 405
OK = 200

# What Cloudflare's own tool leaves out of a site, by the list in its source
# (`packages/wrangler/src/pages/validate.ts` of cloudflare/workers-sdk, as read on
# 11 December 2026). Pages may treat these names as its own, so a folder that
# holds one is refused whole: a file left out in silence is a broken link that
# nobody is told about.
ROOT_ONLY = frozenset({"_worker.js", "_redirects", "_routes.json", "functions", ".wrangler"})
"""Left out when it is at the root of the site. Deeper, the name is a file like any other."""
ANY_DEPTH = frozenset({"node_modules", ".git"})
"""Left out wherever it is."""
SETTINGS = frozenset({"_headers"})
"""At the root, a setting of the deployment and not a file of the site."""
DROPPED = frozenset({".DS_Store"})
"""What a computer leaves in a folder by itself. It is left out, and nothing links to it."""

TYPES = {
    ".html": "text/html",
    ".css": "text/css",
    ".js": "text/javascript",
    ".json": "application/json",
    ".txt": "text/plain",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".webmanifest": "application/manifest+json",
    ".xml": "application/xml",
}
OTHER_TYPE = "application/octet-stream"


class UploadError(Exception):
    """The site cannot be uploaded, or what was uploaded is not what is served."""


@dataclass(frozen=True)
class Asset:
    """One file of the site: where it is served, where it is on disk, and its key."""

    path: str
    file: Path
    key: str
    size: int

    @property
    def type(self) -> str:
        """Return the content type the file is served with."""
        return TYPES.get(self.file.suffix.lower(), OTHER_TYPE)


@dataclass(frozen=True)
class Request:
    """One request to send: the method, the address, the headers and the body."""

    method: str
    url: str
    headers: Mapping[str, str]
    body: bytes | None = None


Send = Callable[[Request], tuple[int, bytes]]
"""Sends a request and returns the status and the body of the answer."""


def key_of(content: bytes, name: str) -> str:
    """Return the key Cloudflare Pages gives a file with this content and this name."""
    extension = Path(name).suffix[1:]
    return blake3.hexdigest(base64.b64encode(content) + extension.encode())[:KEY_LENGTH]


def assets(site: Path, most_files: int = MOST_FILES, most_bytes: int = MOST_BYTES) -> list[Asset]:
    """Return every file of a built site, in the order of their paths.

    Raises:
        UploadError: the folder holds no first page, a link in place of a file, a
            name that Cloudflare's tool would leave out, more files than Pages
            takes, or a file larger than Pages takes.
    """
    if not (site / "index.html").is_file():
        raise UploadError(f"{site} holds no index.html, so it is not a built site")
    found = []
    for file in sorted(site.rglob("*")):
        parts = file.relative_to(site).parts
        if file.is_symlink():
            raise UploadError(f"{file} is a link, and only files are uploaded")
        if parts[0] in ROOT_ONLY or ANY_DEPTH.intersection(parts):
            raise UploadError(
                f"{file} would be left out of the site, since Cloudflare's tool keeps "
                "its name for something else: the build must not write it"
            )
        if not file.is_file() or file.name in DROPPED:
            continue
        if len(parts) == 1 and file.name in SETTINGS:
            continue
        size = file.stat().st_size
        if size > most_bytes:
            raise UploadError(f"{file} is {size} bytes, and Pages takes at most {most_bytes}")
        found.append((file, "/" + "/".join(parts), size))
    if len(found) > most_files:
        raise UploadError(
            f"{site} holds {len(found)} files, and Pages takes at most {most_files} on this plan"
        )
    return [
        Asset(path, file, key_of(file.read_bytes(), file.name), size) for file, path, size in found
    ]


def batches(
    wanted: Sequence[Asset], files: int = BATCH_FILES, size: int = BATCH_BYTES
) -> Iterator[list[Asset]]:
    """Split the files to send into requests, none over the count or the size."""
    batch: list[Asset] = []
    held = 0
    for asset in wanted:
        if batch and (len(batch) >= files or held + asset.size > size):
            yield batch
            batch, held = [], 0
        batch.append(asset)
        held += asset.size
    if batch:
        yield batch


def send(request: Request) -> tuple[int, bytes]:
    """Send a request over the network, and return the status and the body."""
    asked = urllib.request.Request(  # noqa: S310  (the address is https, written in this module)
        request.url, data=request.body, method=request.method, headers=dict(request.headers)
    )
    try:
        with urllib.request.urlopen(asked, timeout=120) as reply:  # noqa: S310
            return reply.status, reply.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except (urllib.error.URLError, TimeoutError) as error:
        host = urllib.parse.urlsplit(request.url).netloc
        raise UploadError(f"{request.method} to {host} got no answer: {error}") from error


def form(fields: Mapping[str, str]) -> tuple[str, bytes]:
    """Return a form of text fields as a request body, with its content type."""
    boundary = secrets.token_hex(16)
    lines = []
    for name, value in fields.items():
        lines += [f"--{boundary}", f'Content-Disposition: form-data; name="{name}"', "", value]
    lines += [f"--{boundary}--", ""]
    return f"multipart/form-data; boundary={boundary}", "\r\n".join(lines).encode()


class Pages:
    """One Cloudflare Pages project, and the calls that upload a site to it."""

    def __init__(self, account: str, token: str, project: str, send: Send = send) -> None:
        """Remember the account, the token and the project. Nothing is sent yet."""
        self._token = token
        self._send = send
        self._project = f"{API}/accounts/{account}/pages/projects/{project}"
        self._upload_token: str | None = None

    def _call(
        self, method: str, url: str, token: str, body: bytes | None = None, kind: str | None = None
    ) -> tuple[int, Any]:
        headers = {"Authorization": f"Bearer {token}", "User-Agent": AGENT}
        if kind is not None:
            headers["Content-Type"] = kind
        status, raw = self._send(Request(method, url, headers, body))
        try:
            answer = json.loads(raw)
        except ValueError:
            answer = None
        return status, answer

    def _result(self, what: str, status: int, answer: Any) -> Any:  # noqa: ANN401
        """Return the result of an answer of the API, or say why there is none."""
        if status == OK and isinstance(answer, dict) and answer.get("success"):
            return answer.get("result")
        errors = answer.get("errors") if isinstance(answer, dict) else None
        said = "; ".join(str(error.get("message", error)) for error in errors or [])
        raise UploadError(f"Cloudflare refused to {what} (status {status}): {said or 'no reason'}")

    def _account(
        self, what: str, method: str, path: str, fields: Mapping[str, str] | None = None
    ) -> Any:  # noqa: ANN401
        kind, body = form(fields) if fields is not None else (None, None)
        status, answer = self._call(method, self._project + path, self._token, body, kind)
        return self._result(what, status, answer)

    def _fresh_upload_token(self) -> str:
        # Cloudflare's own tool asks with GET. Should that stop being allowed, POST is tried.
        status, answer = self._call("GET", self._project + "/upload-token", self._token)
        if status == NOT_ALLOWED:
            status, answer = self._call("POST", self._project + "/upload-token", self._token)
        result = self._result("give an upload token", status, answer)
        fresh = result.get("jwt") if isinstance(result, dict) else None
        if not isinstance(fresh, str) or not fresh:
            raise UploadError("Cloudflare gave no upload token")
        self._upload_token = fresh
        return fresh

    def _files(self, what: str, path: str, payload: object) -> Any:  # noqa: ANN401
        """Call the part of the API that holds files. A token that ran out is asked for again."""
        body = json.dumps(payload, separators=(",", ":")).encode()
        status, answer = 0, None
        for _ in range(2):
            token = self._upload_token or self._fresh_upload_token()
            status, answer = self._call(
                "POST", f"{API}/pages/assets/{path}", token, body, "application/json"
            )
            if status not in REFUSED:
                break
            self._upload_token = None
        return self._result(what, status, answer)

    def production_branch(self) -> str:
        """Return the branch whose deployments the project serves as production."""
        result = self._account("show the project", "GET", "")
        branch = result.get("production_branch") if isinstance(result, dict) else None
        if not isinstance(branch, str) or not branch:
            raise UploadError("the project names no production branch")
        return branch

    def upload(self, site: Sequence[Asset], say: Callable[[str], None]) -> None:
        """Send the files that Pages does not hold yet, and say that all are in use."""
        keys = sorted({asset.key for asset in site})
        missing = self._files("say which files are missing", "check-missing", {"hashes": keys})
        if not isinstance(missing, list):
            raise UploadError("Cloudflare did not say which files are missing")
        wanted: dict[str, Asset] = {}
        for asset in site:
            if asset.key in missing:
                wanted.setdefault(asset.key, asset)
        say(f"{len(wanted)} of {len(keys)} different files are new to Pages")
        sent = 0
        for batch in batches(list(wanted.values())):
            payload = [
                {
                    "key": asset.key,
                    "value": base64.b64encode(asset.file.read_bytes()).decode(),
                    "metadata": {"contentType": asset.type},
                    "base64": True,
                }
                for asset in batch
            ]
            self._files("take the files", "upload", payload)
            sent += len(batch)
            say(f"sent {sent} of {len(wanted)}")
        self._files("record the files", "upsert-hashes", {"hashes": keys})

    def deploy(self, site: Sequence[Asset], branch: str, commit: str | None) -> str:
        """Create a deployment of the site on a branch, and return its own address."""
        fields = {
            "manifest": json.dumps(
                {asset.path: asset.key for asset in site}, separators=(",", ":")
            ),
            "branch": branch,
        }
        if commit:
            fields["commit_hash"] = commit
            fields["commit_dirty"] = "false"
        result = self._account("create the deployment", "POST", "/deployments", fields)
        url = result.get("url") if isinstance(result, dict) else None
        if not isinstance(url, str) or not url.startswith("https://"):
            raise UploadError("Cloudflare created a deployment and gave no address for it")
        return url.rstrip("/")


def sample(site: Sequence[Asset], count: int = SAMPLE) -> list[Asset]:
    """Return the files to read back: the first page, the largest file, and some spread evenly."""
    chosen = {asset.path: asset for asset in site if asset.path == "/index.html"}
    largest = max(site, key=lambda asset: asset.size)
    chosen.setdefault(largest.path, largest)
    step = max(1, len(site) // count)
    for asset in site[::step][:count]:
        chosen.setdefault(asset.path, asset)
    return list(chosen.values())


def served_at(path: str) -> str:
    """Return the address Pages serves a file at: a folder's first page is the folder."""
    if path.endswith("/index.html"):
        return path[: -len("index.html")]
    return path


def read_back(
    url: str,
    site: Sequence[Asset],
    send: Send = send,
    wait: Callable[[float], None] = time.sleep,
) -> None:
    """Read some files back from a deployment, and compare them with what was sent.

    A new deployment may take a moment to answer, so each file is tried a few
    times.

    Raises:
        UploadError: a file is not served, or is served with other content.
    """
    for asset in sample(site):
        wanted = hashlib.sha256(asset.file.read_bytes()).hexdigest()
        status = 0
        for attempt in range(TRIES):
            if attempt:
                wait(WAIT)
            status, body = send(Request("GET", url + served_at(asset.path), {"User-Agent": AGENT}))
            if status == OK and hashlib.sha256(body).hexdigest() == wanted:
                break
        else:
            raise UploadError(
                f"{url}{served_at(asset.path)} does not serve the file that was sent "
                f"(last status {status})"
            )


def plan(site: Sequence[Asset]) -> str:
    """Say what an upload of the site would send."""
    size = sum(asset.size for asset in site)
    different = len({asset.key for asset in site})
    largest = max(site, key=lambda asset: asset.size)
    return (
        f"{len(site)} files, {different} of them different, {size} bytes in all; "
        f"the largest is {largest.path} at {largest.size} bytes"
    )


def publish(
    site: Sequence[Asset],
    pages: Pages,
    commit: str | None = None,
    say: Callable[[str], None] = print,
    reader: Callable[[str, Sequence[Asset]], None] = read_back,
) -> str:
    """Upload the site, deploy it to the check branch, read it back, then deploy to production.

    Returns the address of the production deployment.
    """
    production = pages.production_branch()
    if production == CHECK_BRANCH:
        raise UploadError(f"the production branch is {production}, which this keeps for checks")
    pages.upload(site, say)
    first = pages.deploy(site, CHECK_BRANCH, commit)
    say(f"deployed to the branch {CHECK_BRANCH} at {first}")
    reader(first, site)
    say("the files read back from it are the files that were sent")
    live = pages.deploy(site, production, commit)
    say(f"deployed to the production branch {production} at {live}")
    reader(live, site)
    say("the files read back from production are the files that were sent")
    return live
