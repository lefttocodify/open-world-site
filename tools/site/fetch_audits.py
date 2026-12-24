"""Fetch the newest audit of each audited country, from the public releases of the audits.

    python3 tools/site/fetch_audits.py --repo OWNER/NAME --out OUT [--summary FILE]

OUT is the folder to write, absent or empty. It gets one folder for each audited
place, with the summary of its audit, its findings, and `release.json`, which
names the release. The command holds each file to its contract and the two to each
other, and writes OUT only when all of them agree: `sitelib/releases.py` and
`sitelib/health.py` say what is refused. It sends no credential.

With `--summary`, it adds a line to FILE for each audit, which a workflow shows on
the page of its run.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sitelib import releases
from sitelib.fetch import FetchError


def main(argv: Sequence[str] | None = None) -> int:
    """Fetch the audits, and say which."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--repo", required=True, help="the audits repository, as owner/name")
    parser.add_argument("--out", type=Path, required=True, help="the folder to write, empty")
    parser.add_argument("--summary", type=Path, help="a file to add what was fetched to")
    arguments = parser.parse_args(argv)
    try:
        audits = releases.fetch(arguments.repo, arguments.out)
    except FetchError as error:
        print(f"fetch_audits.py: {error}", file=sys.stderr)
        return 1
    said = [
        f"Fetched the audit {audit.tag.name} of {audit.repo}, with "
        f"{audit.summary['findings']['total']} findings."
        for audit in audits.values()
    ] or [f"{arguments.repo} has published no audit."]
    print("\n".join(said))
    if arguments.summary is not None:
        with arguments.summary.open("a", encoding="utf-8") as file:
            file.write("\n\n".join(said) + "\n\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
