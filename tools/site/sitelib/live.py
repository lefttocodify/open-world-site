"""Say whether the live site is behind what a deploy would put there now.

The deploy runs on a schedule as well as on each push. A scheduled run that
finds nothing new builds nothing and deploys nothing, and this is how it finds
out. The live site is behind when any of three things holds:

- It was not built from the commit of this repository that the run is on. A
  deployed site names its commit in `built.json`, which the build writes. A
  push is deployed by its own run, so this is true only when that run failed,
  or when it was waiting behind another run and a scheduled run took its place.
- The board at the address of the data is not, byte for byte, the board the
  live site serves under `data/`. The laws repository writes a new board with
  each export, so a new export is a new board.
- The newest audits among the public releases are not the ones that `built.json`
  names. Each run of an audit is a release with a tag of its own.

A file that cannot be read counts as behind: the build that follows reads the
same files, and says what is wrong with them.
"""

from __future__ import annotations

import json

from sitelib import build, fetch, releases
from sitelib import export as exports

SMALL = 10_000
"""The most bytes that are read of `built.json`, which holds one short line."""


def body_of(url: str, get: fetch.Get, most: int) -> tuple[bytes | None, str]:
    """Return what an address serves, or None and why it could not be read."""
    try:
        answer = get(url, most)
    except fetch.FetchError as error:
        return None, str(error)
    if answer.status != fetch.OK:
        return None, f"{url} answered with the status {answer.status}"
    if len(answer.body) > most:
        return None, f"{url} is over {most} bytes"
    return answer.body, ""


def other_commit(site: str, commit: str, get: fetch.Get) -> str | None:
    """Return why the site is not known to be built from the commit, or None when it is."""
    stamp, why = body_of(f"{site}/{build.BUILT}", get, SMALL)
    if stamp is None:
        return why
    try:
        built = json.loads(stamp).get("commit")
    except (ValueError, AttributeError):
        built = None
    if built != commit:
        return f"{site} was built from the commit {built}, and this run is on {commit}"
    return None


def other_board(site: str, data: str, get: fetch.Get) -> str | None:
    """Return why the site is not known to serve the board at `data`, or None when it does."""
    theirs, why = body_of(fetch.address(data, exports.BOARD), get, fetch.MOST_BYTES)
    if theirs is None:
        return why
    ours, why = body_of(f"{site}/data/{exports.BOARD}", get, fetch.MOST_BYTES)
    if ours is None:
        return why
    if theirs != ours:
        return f"the board at {data} is not the board that {site} serves"
    return None


def other_audits(site: str, repo: str, get: fetch.Get, feed: fetch.Get) -> str | None:
    """Return why the site is not known to show the newest audits, or None when it does."""
    stamp, why = body_of(f"{site}/{build.BUILT}", get, SMALL)
    if stamp is None:
        return why
    try:
        theirs = {place: tag.name for place, tag in releases.newest(repo, feed).items()}
    except fetch.FetchError as error:
        return str(error)
    ours = json.loads(stamp).get("audits")
    if ours != theirs:
        return f"{site} shows the audits {ours}, and the newest of {repo} are {theirs}"
    return None


def behind(  # noqa: PLR0913, PLR0917  (what a deploy would build from, and what a test replaces)
    site: str,
    commit: str,
    data: str | None = None,
    get: fetch.Get = fetch.get,
    audits: str | None = None,
    feed: fetch.Get = releases.get,
) -> str | None:
    """Return why the live site at `site` is behind, or None when it is not.

    `commit` is the commit of this repository a deploy would build from, `data`
    the address a deploy would fetch the export from, when it has one, and
    `audits` the repository it would fetch the audits from. The boards are
    compared only when the commit is the same, and the audits only when the
    boards are too.
    """
    site = site.rstrip("/")
    why = other_commit(site, commit, get)
    if why is None and data:
        why = other_board(site, data.rstrip("/"), get)
    if why is None and audits:
        why = other_audits(site, audits, get, feed)
    return why
