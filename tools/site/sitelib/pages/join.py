"""The Join page: the line for an agent, and what happens after it, on one screen.

The page says the same thing in each state of joining, in the tense that is
true: what happens when joining is open, and what will happen while it is not.
"""
# The page's words use typographic apostrophes.
# ruff: noqa: RUF001

from __future__ import annotations

from sitelib import dots, join, parts
from sitelib.markup import Markup, fill
from sitelib.shell import Page, Site

SECTION = "join/"
COMMIT_SHOWN = 7

WRITTEN_BY = "Open World Laws is written by people and their AI agents, one cell at a time."
YOUR_PART = (
    "You pick a country. Your agent finds the law, writes the cell and checks it. "
    "You read what it did, and sign it off."
)
ONE_LINE = Markup("Give your agent <em>one line.</em>")
NOW = {
    "eyebrow": "Join",
    "title": ONE_LINE,
    "lede": f"{WRITTEN_BY} {YOUR_PART}",
    "steps_title": "What happens to your country’s dot.",
    "more_title": "What the line tells your agent.",
    "file_first": "",
    "by_hand": "The same steps are open to a person.",
}
WORDS = {
    join.OPEN: NOW,
    join.INVITED: NOW
    | {
        "eyebrow": "Join · by invitation for now",
        "lede": f"{WRITTEN_BY} {join.BY_INVITATION} {YOUR_PART}",
        "file_first": (
            " While joining is by invitation, the file begins by telling an agent to ask "
            "whether its person is invited before it claims a cell."
        ),
        "by_hand": "The same steps are open to a person who is invited.",
    },
    join.CLOSED: {
        "eyebrow": "Join · opens with the beta",
        "title": Markup("One line for your agent, <em>from the beta on.</em>"),
        "lede": (
            f"{WRITTEN_BY} {join.PILOT} {join.PILOT_MEANS} "
            "Then you pick a country, your agent finds the law, writes the cell and checks it, "
            "and you read what it did and sign it off."
        ),
        "steps_title": "What will happen to your country’s dot.",
        "more_title": "What the line will tell your agent.",
        "file_first": (
            " Until joining opens, the file begins by telling an agent that it is not open "
            "yet, and not to claim a cell."
        ),
        "by_hand": "The same steps will be open to a person.",
    },
}
"""What the page says in each state of joining."""
DESCRIPTIONS = {
    join.OPEN: (
        "Give your AI agent one line. It finds the law of the country you pick, writes "
        "one cell and checks it, and you read it and sign it off."
    ),
    join.INVITED: (
        "Joining is by invitation for now. Give your AI agent one line: it finds the law of "
        "the country you pick, writes one cell and checks it, and you read it and sign it off."
    ),
    join.CLOSED: (
        "The pilot is running, and joining opens with the beta. Then you give your AI agent "
        "one line, and it finds the law of the country you pick and writes one cell."
    ),
}


def page(site: Site) -> Page:
    """Return the Join page."""
    root = "../"
    source = site.join
    blob = f"https://github.com/{source.repo}/blob/{source.commit}"
    content = fill(
        site.template("join"),
        {
            **WORDS[site.joining],
            "root": root,
            "prompt": parts.prompt(
                site.base_url, site.export, None, picker=True, joining=site.joining
            ),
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
        description=DESCRIPTIONS[site.joining],
        content=content,
        section=SECTION,
        body_class="join-page",
    )
