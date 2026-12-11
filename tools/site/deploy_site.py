"""Upload a built site to Cloudflare Pages, or say what an upload would send.

    python3 tools/site/deploy_site.py --site SITE --project NAME --dry-run
    python3 tools/site/deploy_site.py --site SITE --project NAME [--commit SHA]

SITE is a folder that `build_site.py` wrote. With `--dry-run` the command reads
the folder, checks it against the limits of Cloudflare Pages, says what it would
send, and sends nothing: it needs no token and opens no connection.

Without it, the command reads the account from `CLOUDFLARE_ACCOUNT_ID` and the
token from `CLOUDFLARE_API_TOKEN`, uploads the files, deploys them to the branch
`check`, reads some of them back, and only then deploys to the project's
production branch and reads them back again. The folder's `_headers` goes with
each deployment, and the first page must come back with the content security
policy it gives. It uses the standard library only.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sitelib import upload


def main(argv: Sequence[str] | None = None) -> int:
    """Read the folder, and upload it or say what an upload would send."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--site", type=Path, required=True, help="the folder of the built site")
    parser.add_argument("--project", required=True, help="the Cloudflare Pages project")
    parser.add_argument("--commit", help="the commit the site was built from")
    parser.add_argument("--dry-run", action="store_true", help="send nothing")
    arguments = parser.parse_args(argv)
    try:
        site = upload.assets(arguments.site)
        settings = upload.settings(arguments.site)
        print(upload.plan(site, settings))
        if arguments.dry_run:
            print(f"dry run: nothing was sent to the project {arguments.project}")
            return 0
        account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
        token = os.environ.get("CLOUDFLARE_API_TOKEN", "")
        if not account or not token:
            print(
                "deploy_site.py: CLOUDFLARE_ACCOUNT_ID or CLOUDFLARE_API_TOKEN is not set",
                file=sys.stderr,
            )
            return 1
        pages = upload.Pages(account, token, arguments.project)
        upload.publish(site, pages, arguments.commit, settings=settings)
    except upload.UploadError as error:
        print(f"deploy_site.py: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
