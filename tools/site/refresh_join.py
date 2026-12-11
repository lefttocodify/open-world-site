"""Copy the laws repository's prompt and AGENTS.md again, or check the copies against it.

    python3 tools/site/refresh_join.py --laws CHECKOUT --commit SHA
    python3 tools/site/refresh_join.py --laws CHECKOUT --check

CHECKOUT is a checkout of lefttocodify/open-world-laws. The first form copies its
README.md and AGENTS.md into `site/join/` and records the commit, which is the
commit the checkout is at. The second writes nothing: it ends with 1 when a copy
is no longer the file in the checkout, which means `/join.txt` would tell an
agent something the repository no longer says.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sitelib import join

FOLDER = Path(__file__).resolve().parents[2] / "site" / "join"
REPO = "lefttocodify/open-world-laws"


def main(argv: Sequence[str] | None = None) -> int:
    """Copy the files, or compare the copies with the checkout."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument(
        "--laws", type=Path, required=True, help="a checkout of the laws repository"
    )
    parser.add_argument("--commit", help="the commit the checkout is at")
    parser.add_argument("--check", action="store_true", help="compare, and write nothing")
    arguments = parser.parse_args(argv)
    if arguments.check:
        found = join.differences(FOLDER, arguments.laws)
        for line in found:
            print(f"refresh_join.py: {line}", file=sys.stderr)
        if found:
            print(
                "refresh_join.py: the copies have drifted from the laws repository: "
                "run it again with --commit, and read what changed",
                file=sys.stderr,
            )
            return 1
        print("the copies are the files of the checkout")
        return 0
    if not arguments.commit:
        parser.error("--commit is needed to copy the files")
    try:
        join.refresh(FOLDER, arguments.laws, REPO, arguments.commit)
    except join.JoinError as error:
        print(f"refresh_join.py: {error}", file=sys.stderr)
        return 1
    print(f"copied README.md and AGENTS.md of {REPO} at {arguments.commit}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
