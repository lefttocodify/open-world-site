"""The page for an address with no page, which the host answers with the status 404.

Cloudflare Pages serves a `404.html` at the root of a site for every address
that has no file. A site without one is taken for a single-page application, and
every such address is answered with the first page and the status 200.
"""

from __future__ import annotations

from sitelib.markup import fill
from sitelib.shell import Page, Site

PATH = "404.html"
"""Where the host looks for the page, at the root of the site."""
NO_SECTION = "none"
"""The page belongs to no item of the menu, so none is marked as the current one."""


def page(site: Site) -> Page:
    """Return the page, with links that start at the root of the site."""
    return Page(
        path=PATH,
        title="No such page · Open World Laws",
        description="Nothing is at this address of Open World Laws.",
        content=fill(site.template("missing"), {"root": "/"}),
        section=NO_SECTION,
        body_class="missing-page",
        anywhere=True,
    )
