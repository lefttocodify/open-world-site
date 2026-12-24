"""Say whether the live site is behind what a deploy would put there now.

    python3 tools/site/check_live.py --site URL --commit SHA [--data URL]
        [--audits OWNER/NAME] [--result FILE] [--summary FILE]

The site at `--site` is behind when its `built.json` does not name the commit
SHA of this repository, when the board it serves is not the board at the
address `--data`, which is where the export is served, or when the audits it
shows are not the newest that the repository `--audits` has released:
`sitelib/live.py` says why those three. Without `--data` or `--audits`, or with an
empty one, that part is not compared.

The command says what it found and ends with 0 either way. With `--result`, it
adds the line `behind=true` or `behind=false` to FILE, which is how a step of a
workflow passes it on, and with `--summary` it adds what it found to FILE, which
a workflow shows on the page of its run.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sitelib import live


def add(file: Path | None, line: str) -> None:
    """Add a line to a file, when one is given."""
    if file is not None:
        with file.open("a", encoding="utf-8") as opened:
            opened.write(line + "\n")


def main(argv: Sequence[str] | None = None) -> int:
    """Compare the live site with what a deploy would build from, and say what was found."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--site", required=True, help="where the live site is served")
    parser.add_argument("--commit", required=True, help="the commit a deploy would build from")
    parser.add_argument("--data", help="where the export is served, when it is")
    parser.add_argument("--audits", help="the repository that releases the audits, as owner/name")
    parser.add_argument("--result", type=Path, help="a file to add behind=true or false to")
    parser.add_argument("--summary", type=Path, help="a file to add what was found to")
    arguments = parser.parse_args(argv)
    why = live.behind(
        arguments.site, arguments.commit, arguments.data or None, audits=arguments.audits or None
    )
    if why is None:
        said = (
            f"Nothing to deploy: {arguments.site} was built from the commit {arguments.commit}"
            + (f", serves the board that is at {arguments.data}" if arguments.data else "")
            + (f", shows the newest audits of {arguments.audits}" if arguments.audits else "")
            + "."
        )
    else:
        said = f"The live site is behind: {why}."
    print(said)
    add(arguments.summary, said + "\n")
    add(arguments.result, f"behind={'false' if why is None else 'true'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
