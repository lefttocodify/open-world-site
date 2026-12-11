"""Build the Open World Laws website from a folder of exported data files.

    python3 tools/site/build_site.py --data EXPORT --out OUT [--base-url URL]

EXPORT is a folder that holds `board.json`, `cells/` and `matrix/`, as the export
of lefttocodify/open-world-laws writes them. OUT is the folder to write the site
into, absent or empty. The pages link to each other with relative links, so OUT
can be served from any folder: `python3 -m http.server --directory OUT`.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sitelib import build

SOURCE = Path(__file__).resolve().parents[2] / "site"
BASE_URL = "https://lefttocodify.com"


def main(argv: Sequence[str] | None = None) -> int:
    """Run the build, and say what it wrote."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--data", type=Path, required=True, help="the export folder")
    parser.add_argument("--out", type=Path, required=True, help="the folder to write, empty")
    parser.add_argument("--base-url", default=BASE_URL, help="where the site is served")
    parser.add_argument("--source", type=Path, default=SOURCE, help="the site's own files")
    arguments = parser.parse_args(argv)
    try:
        built = build.build(arguments.data, arguments.source, arguments.out, arguments.base_url)
    except build.BuildError as error:
        print(f"build_site.py: {error}", file=sys.stderr)
        return 1
    print(f"{built.pages} pages, {built.files} files in all, written to {arguments.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
