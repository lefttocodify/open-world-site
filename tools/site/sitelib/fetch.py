"""Fetch an export from a public address into a folder, and refuse one that is not whole.

The laws repository writes its export to a bucket after each merge to its main
branch, and the bucket is served at a public address. This reads the export
from there with no credential, so the job that builds the site still holds no
secret. It uses the standard library only.

It asks for `board.json` first, and then for the files the board lists: the
file of each merged cell, and the file of each topic at its version. It never
asks the address what it holds. A file the board does not list, such as the
file of a cell whose merge was reverted, stays where it is and is not read.

A file is refused, and with it the whole export, when the address does not
answer for it with the status 200, when it is over the size a file may have,
when it is not one JSON object, when it breaks its contract, when it says it is
made up, or when it holds another cell or topic than its path names.

The bucket is filled one file at a time. While that runs, the address can hold
the board of one export beside the cells of the one before. So every file must
be of the board's own export: it must carry the board's `built_from`, which
names the commit, the ledger's commit and the pin of the texts, and the board's
`generated_at`. A file of another export, and a listed file that is not there,
may only mean that an upload is running, so the fetch waits and starts again
from the board, a few times, before it gives up.

The folder is written beside where it is wanted and moved there at the end, so
it exists only when the export in it is whole.
"""

from __future__ import annotations

import dataclasses
import email.message
import http.client
import json
import re
import shutil
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from sitelib import contracts
from sitelib import export as exports
from sitelib.export import Json

AGENT = "site-build/1 (python-urllib)"
SECURE = "https://"
MOST_BYTES = 25 * 1024 * 1024
"""The largest file that is read: 25 MiB, which is the largest that Cloudflare Pages serves."""
TRIES = 3
WAIT = 30.0
"""How often an export is read from its board on, and how long is waited between two tries."""
TIMEOUT = 60
OK = 200
NOT_FOUND = 404
SHOWN = 3
"""How many of the lines that say how a file breaks its contract are shown."""
SAFE = re.compile(r"(?:[A-Za-z0-9][A-Za-z0-9._-]*/)*[A-Za-z0-9][A-Za-z0-9._-]*\.json")
"""A path that stays inside the folder it is written into."""


class FetchError(Exception):
    """The export at the address cannot be used."""


class UnsettledError(FetchError):
    """The address holds files of more than one export, as it may while an upload runs."""


@dataclass(frozen=True)
class Answer:
    """What an address answered: the status, and the body up to one byte over what was asked."""

    status: int
    body: bytes


Get = Callable[[str, int], Answer]
"""Asks for an address, and reads at most one byte more than the number given."""


@dataclass(frozen=True)
class Fetched:
    """What a fetch wrote."""

    folder: Path
    files: int
    size: int
    cells: int
    built_from: Json
    generated_at: str

    def describe(self) -> str:
        """Say what was fetched, in one sentence."""
        return (
            f"the export of {self.built_from['repo']} at the commit {self.built_from['commit']}, "
            f"generated at {self.generated_at}: {self.files} files with {self.cells} merged "
            f"cells, {self.size} bytes in all"
        )


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Follow no redirect: an answer that sends the reader elsewhere is an answer to refuse."""

    def redirect_request(  # noqa: PLR0913, PLR0917  (the signature is the standard library's)
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: email.message.Message,
        newurl: str,
    ) -> None:
        """Return no request to follow, so that the redirect itself is the answer."""


def get(url: str, most: int) -> Answer:
    """Ask for an address over the network, and read at most one byte more than `most`.

    Raises:
        FetchError: the address gave no answer.
    """
    if not url.startswith(SECURE):
        raise FetchError(f"{url} is not an {SECURE} address")
    opener = urllib.request.build_opener(NoRedirect)
    asked = urllib.request.Request(url, headers={"User-Agent": AGENT})  # noqa: S310  (https, above)
    try:
        with opener.open(asked, timeout=TIMEOUT) as reply:
            return Answer(reply.status, reply.read(most + 1))
    except urllib.error.HTTPError as error:
        return Answer(error.code, b"")
    except (OSError, http.client.HTTPException) as error:
        raise FetchError(f"{url} gave no answer: {error}") from error


def address(url: str, path: str) -> str:
    """Return the address of a file of an export that is served at `url`."""
    return f"{url.rstrip('/')}/{urllib.parse.quote(path)}"


def read(url: str, path: str, get: Get, most: int) -> bytes:
    """Read one file of the export.

    Raises:
        UnsettledError: the address has no such file.
        FetchError: the address does not answer with the status 200, or the file
            is over the size.
    """
    where = address(url, path)
    answer = get(where, most)
    if answer.status == NOT_FOUND:
        raise UnsettledError(f"{where} is listed by the board, and is not there")
    if answer.status != OK:
        raise FetchError(f"{where} answered with the status {answer.status}")
    if len(answer.body) > most:
        raise FetchError(f"{where} is over {most} bytes, which is the most a file may have")
    return answer.body


def parsed(where: str, body: bytes) -> Json:
    """Return the JSON object a file holds.

    Raises:
        FetchError: the file is not one JSON object in UTF-8.
    """
    try:
        data = json.loads(body.decode("utf-8"))
    except ValueError as error:
        raise FetchError(f"{where} cannot be read as JSON: {error}") from error
    if not isinstance(data, dict):
        raise FetchError(f"{where} does not hold one JSON object")
    return data


def kept(where: str, kind: str, data: Json) -> Json:
    """Return a file's data once it keeps its contract and does not say it is made up.

    Raises:
        FetchError: it breaks the contract, or it carries the field `fixture`.
    """
    found = contracts.errors(kind, data)
    if found:
        more = f", and {len(found) - SHOWN} more" if len(found) > SHOWN else ""
        raise FetchError(
            f"{where} breaks the contract {kind}/1: {'; '.join(found[:SHOWN])}{more}. "
            "If the contract has changed, copy the new schemas into tools/site/schemas/"
        )
    if "fixture" in data:
        raise FetchError(
            f"{where} says it is made up, and a site for visitors is not built from it"
        )
    return data


def listed(board: Json) -> list[tuple[str, str]]:
    """Return the files a board lists, each with its kind: its merged cells, then its topics.

    Raises:
        FetchError: a path would leave the folder.
    """
    found = [
        (contracts.CELL, exports.cell_path(cell["cell"]))
        for entry in board["jurisdictions"]
        for cell in entry["cells"]
        if cell["state"] in exports.MERGED_STATES
    ]
    found += [
        (contracts.MATRIX, exports.matrix_path(topic["topic"], topic["topic_version"]))
        for topic in board["topics"]
    ]
    for _, path in found:
        if not SAFE.fullmatch(path):
            raise FetchError(f"the board lists {path!r}, which is no path of an export")
    return list(dict.fromkeys(found))


def named(kind: str, data: Json) -> str:
    """Return the path a cell's file or a matrix file belongs at, by what it holds."""
    if kind == contracts.CELL:
        return exports.cell_path(str(data.get("cell")))
    return exports.matrix_path(str(data.get("topic")), int(data.get("topic_version", 0)))


def write(folder: Path, path: str, body: bytes) -> None:
    """Write one file of the export as it was read, byte for byte."""
    target = folder / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)


def once(url: str, folder: Path, get: Get, most: int) -> Fetched:
    """Read the board and every file it lists into an empty folder.

    Raises:
        UnsettledError: a listed file is not there, or is of another export than the board.
        FetchError: a file cannot be used.
    """
    where = address(url, exports.BOARD)
    try:
        body = read(url, exports.BOARD, get, most)
    except UnsettledError as error:
        raise FetchError(f"{where} is not there, so the address holds no export") from error
    board = kept(where, contracts.BOARD, parsed(where, body))
    write(folder, exports.BOARD, body)
    size = len(body)
    files = listed(board)
    for kind, path in files:
        where = address(url, path)
        body = read(url, path, get, most)
        data = parsed(where, body)
        for key in ("built_from", "generated_at"):
            if data.get(key) != board[key]:
                raise UnsettledError(
                    f"{where} is of another export than the board: its {key} is "
                    f"{json.dumps(data.get(key))}, and the board's is {json.dumps(board[key])}"
                )
        kept(where, kind, data)
        if named(kind, data) != path:
            raise FetchError(f"{where} holds what belongs at {named(kind, data)}")
        write(folder, path, body)
        size += len(body)
    try:
        exports.load(folder)
    except exports.ExportError as error:
        raise FetchError(f"the export at {url} cannot be built from: {error}") from error
    cells = sum(1 for kind, _ in files if kind == contracts.CELL)
    return Fetched(folder, len(files) + 1, size, cells, board["built_from"], board["generated_at"])


def fetch(  # noqa: PLR0913, PLR0917  (where from and where to, and the parts a test replaces)
    url: str,
    out: Path,
    get: Get = get,
    wait: Callable[[float], None] = time.sleep,
    say: Callable[[str], None] = print,
    most: int = MOST_BYTES,
) -> Fetched:
    """Fetch the export served at `url` into `out`, which is absent or empty.

    Raises:
        FetchError: the export cannot be used, or the address still holds files
            of more than one export after a few tries. `out` is then as it was.
    """
    if not url.startswith(SECURE):
        raise FetchError(f"{url!r} is not an {SECURE} address")
    if out.exists() and any(out.iterdir()):
        raise FetchError(f"{out} is not empty")
    out.parent.mkdir(parents=True, exist_ok=True)
    unsettled = "nothing was read"
    for attempt in range(TRIES):
        if attempt:
            say(f"{unsettled}: an upload may be running, so starting again in {WAIT:.0f} seconds")
            wait(WAIT)
        staging = Path(tempfile.mkdtemp(prefix=f"{out.name}-", dir=out.parent))
        try:
            fetched = once(url, staging, get, most)
        except UnsettledError as error:
            unsettled = str(error)
            shutil.rmtree(staging)
            continue
        except BaseException:
            shutil.rmtree(staging)
            raise
        if out.exists():
            out.rmdir()
        staging.replace(out)
        return dataclasses.replace(fetched, folder=out)
    raise FetchError(f"{unsettled}, and was so {TRIES} times")
