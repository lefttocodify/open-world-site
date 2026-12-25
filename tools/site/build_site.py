"""Build the Open World Laws website from a folder of exported data files.

    python3 tools/site/build_site.py --data EXPORT --out OUT [--base-url URL] [--joining STATE]
        [--commit SHA] [--audits AUDITS] [--checking STATE]

EXPORT is a folder that holds `board.json`, `cells/` and `matrix/`, as the export
of lefttocodify/open-world-laws writes them. OUT is the folder to write the site
into, absent or empty. The pages link to each other with relative links, so OUT
can be served from any folder: `python3 -m http.server --directory OUT`.

STATE says whether a visitor can join: `closed`, `invited` or `open`. Without it
the site says that joining is closed, which is right while the project is in its
pilot. A site built from made-up data shows the open state unless told otherwise.

SHA is the commit of this repository the build runs on. With it, the site holds
`built.json`, which names the commit. The deploy gives it, so that a later run
can read from the live site which commit it was built from.

AUDITS is a folder of audits, as `fetch_audits.py` writes it. The page of each place
in it gets a tab that shows its audit. Without it, no page has one. `--checking` says
whether a visitor can check its findings, `closed` or `open`, and is closed unless given.

A country's summary with a broken link is left out, and a line says so in the form that
GitHub Actions shows as a warning on the run.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sitelib import build, checking, join

SOURCE = Path(__file__).resolve().parents[2] / "site"
BASE_URL = "https://lefttocodify.com"


def main(argv: Sequence[str] | None = None) -> int:
    """Run the build, and say what it wrote."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--data", type=Path, required=True, help="the export folder")
    parser.add_argument("--out", type=Path, required=True, help="the folder to write, empty")
    parser.add_argument("--base-url", default=BASE_URL, help="where the site is served")
    parser.add_argument("--source", type=Path, default=SOURCE, help="the site's own files")
    parser.add_argument(
        "--joining",
        choices=join.JOINING,
        help="whether a visitor can join: closed unless given, or open for made-up data",
    )
    parser.add_argument("--commit", help="the commit of this repository the build runs on")
    parser.add_argument("--audits", type=Path, help="a folder of audits, one for each place")
    parser.add_argument(
        "--checking",
        choices=checking.CHECKING,
        default=checking.CLOSED,
        help="whether a visitor can check findings: closed unless given",
    )
    arguments = parser.parse_args(argv)
    try:
        built = build.build(
            arguments.data,
            arguments.source,
            arguments.out,
            arguments.base_url,
            arguments.joining,
            arguments.commit,
            arguments.audits,
            arguments.checking,
        )
    except build.BuildError as error:
        print(f"build_site.py: {error}", file=sys.stderr)
        return 1
    for warning in built.warnings:
        print(warning.annotation())
    print(
        f"{built.pages} pages, {built.files} files in all, written to {arguments.out}, "
        f"with joining {built.joining} and checking {built.checking}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
