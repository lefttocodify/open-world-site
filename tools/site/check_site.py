"""Check a built site: broken links inside it, pages over the size budget, and broken HTML.

    python3 tools/site/check_site.py SITE [--budget BYTES] [--cell-budget BYTES]

SITE is a folder that `build_site.py` wrote. The command lists every problem and
ends with 1 if there is one.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sitelib import audit


def main(argv: Sequence[str] | None = None) -> int:
    """Run the checks, and list what they found."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("site", type=Path, help="the folder of the built site")
    parser.add_argument("--budget", type=int, default=audit.PAGE_BUDGET, help="bytes a page")
    parser.add_argument(
        "--cell-budget", type=int, default=audit.CELL_BUDGET, help="bytes a cell's page"
    )
    arguments = parser.parse_args(argv)
    problems = audit.check(arguments.site, arguments.budget, arguments.cell_budget)
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        print(f"check_site.py: {len(problems)} problems in {arguments.site}", file=sys.stderr)
        return 1
    print(
        f"no broken link, no page over {arguments.budget} bytes, no cell's page over "
        f"{arguments.cell_budget} bytes and no broken HTML"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
