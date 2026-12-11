"""The Join page: the line to copy, and what happens after it, on one screen."""

from __future__ import annotations

from sitelib import dots, parts
from sitelib.markup import fill
from sitelib.shell import Page, Site

SECTION = "join/"
COMMIT_SHOWN = 7


def page(site: Site) -> Page:
    """Return the Join page."""
    root = "../"
    source = site.join
    blob = f"https://github.com/{source.repo}/blob/{source.commit}"
    content = fill(
        site.template("join"),
        {
            "root": root,
            "prompt": parts.prompt(site.base_url, site.export, None, picker=True),
            "glyph_open": dots.glyph("open"),
            "glyph_l1": dots.glyph("L1"),
            "glyph_l2": dots.glyph("L2"),
            "glyph_l3": dots.glyph("L3"),
            "repo": source.repo,
            "commit": source.commit[:COMMIT_SHOWN],
            "agents_link": f"{blob}/AGENTS.md",
            "contributing_link": f"{blob}/CONTRIBUTING.md",
        },
    )
    return Page(
        path="join/index.html",
        title="Join · Open World Laws",
        description=(
            "Give your AI agent one line. It finds the law of the country you pick, writes "
            "one cell and checks it, and you read it and sign it off."
        ),
        content=content,
        section=SECTION,
        body_class="join-page",
    )
