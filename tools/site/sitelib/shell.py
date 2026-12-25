"""What every page shares: the head, the menu, the footer with the notice, and the links.

The footer gives the address to write to, which is `CONTACT` here and is written
nowhere else: the pages that show it take it from `contact`.

Every link a page writes is relative to the page, so the built site works from
any folder of any file server. The one page that differs is the page for an
address with no page: the host serves it at any address, so its links start at
the root of the site.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from sitelib import checking, dots, values
from sitelib.export import Export
from sitelib.health import Audit
from sitelib.join import Source
from sitelib.markup import Markup, fill, h
from sitelib.summaries import Summary
from sitelib.tilemap import Tiles

MENU = (
    ("Map", ""),
    ("Compare", "compare/"),
    ("Join", "join/"),
    ("Leaderboard", "leaderboard/"),
    ("About", "about/"),
)
COMMIT_SHOWN = 7
CONTACT = "karla@lefttocodify.com"
"""The address to write to about the project. Change it here, and every page follows."""


MADE_UP = "Made-up data"
"""What a site built from made-up data says first, in its banner and in each title."""


@dataclass(frozen=True)
class Site:
    """What the pages are built from: the export, the tile map, the templates and the settings."""

    export: Export
    tiles: Tiles
    templates: Mapping[str, str]
    version: str
    """A short hash of the styles, scripts and fonts: the folder under `assets/` they are in."""
    fonts: str
    """A short hash of the fonts alone: the folder under `fonts/` they are in."""
    base_url: str
    """Where the site is served, without a slash at the end: for links that must be whole."""
    join: Source
    """The laws repository's prompt and AGENTS.md, which `/join.txt` is written from."""
    joining: str
    """Whether a visitor can join: `closed`, `invited` or `open`, as `sitelib.join` names them."""
    audits: Mapping[str, Audit] = field(default_factory=dict)
    """The audit of each place whose whole collection was read, by the place's id."""
    checking: str = checking.CLOSED
    """Whether a visitor can check findings: `closed` or `open`, as `sitelib.checking` has it."""
    summaries: Mapping[str, Summary] = field(default_factory=dict)
    """The plain-language summary of each place that has one, by the place's id."""
    sections: frozenset[str] = frozenset(target for _, target in MENU)
    """The menu items that have a page. Another would be shown, and would not be a link."""

    def template(self, name: str) -> str:
        """Return a template by its file name, without `.html`."""
        return self.templates[name]


@dataclass(frozen=True)
class Page:
    """One page: where it is written, what its head says and what its body holds."""

    path: str
    """The file's path in the built site, such as `jurisdictions/ES/index.html`."""
    title: str
    description: str
    content: Markup
    section: str = ""
    """The menu item the page belongs to, as its path: `` for the map."""
    scripts: Sequence[str] = field(default_factory=tuple)
    """The page's own scripts, by file name in the folder of the scripts."""
    body_class: str = ""
    anywhere: bool = False
    """Whether the host serves the page at addresses other than its own, as it does the
    page for an address with no page. Its links then start at the root of the site."""


def root_of(path: str) -> str:
    """Return the relative path from a page to the site's root, ending in a slash."""
    return "../" * path.count("/") or "./"


def root_for(page: Page) -> str:
    """Return what a page's links into the site begin with.

    That is the relative path to the root, or `/` for a page that the host serves
    at any address.
    """
    return "/" if page.anywhere else root_of(page.path)


def menu(site: Site, page: Page, root: str) -> Markup:
    """Return the five menu items, the current one marked."""
    items = []
    for name, target in MENU:
        if target not in site.sections:
            items.append(h("span", name, cls="menu-item soon", title="This page is not built yet"))
            continue
        current = "page" if page.section == target else None
        items.append(h("a", name, cls="menu-item", href=root + target, aria_current=current))
    return Markup("".join(items))


def built_from(export: Export) -> Markup:
    """Say what the data was built from: the commit, the time and the text mirror's pin."""
    source = export.board["built_from"]
    commit = str(source["commit"])
    link = h(
        "a",
        commit[:COMMIT_SHOWN],
        href=f"https://github.com/{source['repo']}/commit/{commit}",
    )
    day = values.date(str(export.board["generated_at"])[:10])
    return Markup(f"Built from {source['repo']} at {link}, data generated on {day}.")


def contact() -> Markup:
    """Return the word "Contact" and the address, as a link that opens a message to it."""
    return Markup(f"Contact: {h('a', CONTACT, href=f'mailto:{CONTACT}')}")


def fixture_banner(export: Export) -> Markup | None:
    """Return the banner that a site built from made-up data carries on every page."""
    if export.fixture is None:
        return None
    return h(
        "p",
        h("strong", f"{MADE_UP}. "),
        h(
            "span",
            "This build is for design work: every count, answer and name of a person on it is "
            "invented, and nothing on it says what any law says.",
            cls="fixture-long",
        ),
        h("span", "Nothing here says what any law says.", cls="fixture-short"),
        cls="fixture",
        role="note",
    )


def render(site: Site, page: Page) -> str:
    """Return a page's whole HTML document."""
    root = root_for(page)
    board = site.export.board
    assets = f"{root}assets/{site.version}/"
    scripts = [h("script", type="module", src=assets + name) for name in page.scripts]
    return fill(
        site.template("page"),
        {
            "title": page.title if site.export.fixture is None else f"{MADE_UP} · {page.title}",
            "description": page.description,
            "root": root,
            "base_url": site.base_url,
            "assets": assets,
            "fonts": f"{root}fonts/{site.fonts}/",
            "scripts": Markup("".join(scripts)),
            "body_class": page.body_class,
            "fixture_banner": fixture_banner(site.export) or Markup(""),
            "menu": menu(site, page, root),
            "content": page.content,
            "notice": board["notice"],
            "attribution": board["licence"]["attribution"],
            "law_text": board["licence"]["law_text"],
            "built_from": built_from(site.export),
            "repo": board["built_from"]["repo"],
            "contact": contact(),
            "sprite": dots.sprite(),
        },
    )
