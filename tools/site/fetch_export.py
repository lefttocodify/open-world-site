"""Fetch the export the site is built from, from the public address it is served at.

    python3 tools/site/fetch_export.py --url URL --out OUT [--summary FILE]

URL is where the laws repository's export is served, such as
`https://data.lefttocodify.com`, and OUT is the folder to write, absent or
empty. The command reads `board.json` and the files the board lists, holds each
to its contract and to the board's own export, and writes OUT only when all of
them agree: `sitelib/fetch.py` says what is refused. It sends no credential.

With `--summary`, it adds a line to FILE that says what it fetched, which a
workflow shows on the page of its run.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sitelib import fetch


def main(argv: Sequence[str] | None = None) -> int:
    """Fetch the export, and say what was fetched."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--url", required=True, help="where the export is served")
    parser.add_argument("--out", type=Path, required=True, help="the folder to write, empty")
    parser.add_argument("--summary", type=Path, help="a file to add what was fetched to")
    arguments = parser.parse_args(argv)
    try:
        fetched = fetch.fetch(arguments.url, arguments.out)
    except fetch.FetchError as error:
        print(f"fetch_export.py: {error}", file=sys.stderr)
        return 1
    said = f"Fetched from {arguments.url}: {fetched.describe()}."
    print(said)
    if arguments.summary is not None:
        with arguments.summary.open("a", encoding="utf-8") as file:
            file.write(said + "\n\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
