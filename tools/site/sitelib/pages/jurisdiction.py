"""A jurisdiction's page: its world of cells, each topic as a card, and where its law is."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from itertools import groupby
from typing import Any

from sitelib import dots, join, parts, values
from sitelib.markup import Markup, fill, h
from sitelib.pages import statutes
from sitelib.pages.cell import SECOND_READING
from sitelib.shell import Page, Site
from sitelib.summaries import Link, cited

KINDS = {
    "iso-3166-1": "ISO 3166-1",
    "iso-3166-2": "ISO 3166-2",
    "local": "A place below",
    "supranational": "Supranational",
}
LEGEND = ("open", "blocked", "L1", "L2", "L3")


def path_of(jurisdiction: str) -> str:
    """Return the folder of a jurisdiction's page in the built site."""
    return f"jurisdictions/{jurisdiction}/"


def place_dot(site: Site, entry: Mapping[str, Any]) -> Markup:
    """Return the jurisdiction's own dot, as the map shows it: the map's dot travels here."""
    x, y = 0.5, 0.5
    if entry["jurisdiction"] in site.tiles.places:
        column, row = site.tiles.place(entry["jurisdiction"])
        x, y = (column + 0.5) / site.tiles.columns, (row + 0.5) / site.tiles.rows
    classes, style = dots.place_look(entry, x, y, site.tiles.columns)
    return h("span", h("i"), cls=f"place-dot {classes}", style=style)


def world(cells: list[dict[str, Any]], titles: Mapping[str, str]) -> Markup:
    """Return the jurisdiction's cells as a round world of dots, each a link to its card."""
    places = dots.disc(len(cells))
    columns = max(column for column, _ in places) + 1
    rows = max(row for _, row in places) + 1
    links = [
        h(
            "a",
            dots.glyph(cell["state"]),
            h("span", f"{titles[cell['topic']]}: {dots.STATE_LABELS[cell['state']]}", cls="sr"),
            cls=f"tile state-{cell['state']}",
            href=f"#{cell['topic']}",
            style=f"grid-area:{row + 1}/{column + 1}",
            data_name=titles[cell["topic"]],
            data_state=dots.STATE_SHORT[cell["state"]],
        )
        for cell, (column, row) in zip(cells, places, strict=True)
    ]
    return h(
        "nav",
        links,
        cls="world world-place",
        aria_label="Its cells, one dot for each topic",
        style=f"--cols:{columns};--rows:{rows}",
    )


def legend(states: set[str]) -> Markup:
    """Return the legend of the states: the five, and `merged` only where a cell has it."""
    shown = [*LEGEND[:2], *(["merged"] if "merged" in states else []), *LEGEND[2:]]
    return h(
        "ul",
        [h("li", dots.glyph(state), dots.STATE_LABELS[state]) for state in shown],
        cls="state-legend",
        aria_label="The states of a cell",
    )


def action(site: Site, cell: Mapping[str, Any], root: str) -> Markup | None:
    """Return what a card offers: the cell's page, the line to copy, or why it is blocked."""
    jurisdiction, _, topic = str(cell["cell"]).partition(":")
    state = cell["state"]
    if state == "blocked":
        return h("p", str(cell["blocked_reason"]), cls="card-note")
    if state != "open":
        return h("a", "Read the cell", cls="more", href=f"{root}cells/{jurisdiction}/{topic}/")
    if not cell["scope_known"]:
        return h("p", "Whether this tier sets the topic is not known yet.", cls="card-note")
    claim = cell["claim"]
    if claim is not None:
        login = claim["account"]["login"] or "an account"
        return h("p", f"Claimed by {login} since {values.date(claim['since'])}.", cls="card-note")
    if site.joining == join.CLOSED:
        return h("p", "Not written yet.", cls="card-note")
    return h(
        "button",
        "Copy the line for this cell",
        type="button",
        cls="copy-small",
        data_copy_text=parts.prompt_line(site.base_url, None, str(cell["cell"])),
    )


def card(site: Site, cell: Mapping[str, Any], topic: Mapping[str, Any], root: str) -> Markup:
    """Return one topic's card.

    The board says a cell's state, flags and marks, and what its level rests on.
    Whether it has been reviewed, and how, is in the cell's own file, which a
    merged cell has. A board written before `rests_on` has none, and its cards
    are as they were.
    """
    merged = site.export.cells.get(str(cell["cell"]))
    reviews = merged["reviews"] if merged is not None else ()
    return h(
        "li",
        h("span", dots.glyph(cell["state"]), cls="card-dot"),
        h(
            "div",
            h("h3", str(topic["title"])),
            h("p", str(topic["question"]), cls="card-question"),
            cls="card-body",
        ),
        h(
            "div",
            h("span", dots.STATE_LABELS[cell["state"]], cls="state-words"),
            dots.badges([*cell["flags"], *cell["marks"]], reviews, cell.get("rests_on")),
            cls="card-state",
        ),
        h("div", action(site, cell, root), cls="card-act"),
        cls=f"card state-{cell['state']}",
        id=str(cell["topic"]),
    )


def groups(site: Site, entry: Mapping[str, Any], root: str) -> Markup:
    """Return the cards, grouped by the domain of their topic."""
    topics = {topic["topic"]: topic for topic in site.export.board["topics"]}
    sections = []
    for name, cells in groupby(entry["cells"], key=lambda cell: parts.domain(cell["topic"])):
        cards = [card(site, cell, topics[cell["topic"]], root) for cell in cells]
        sections.append(h("section", h("h3", name, cls="label"), h("ul", cards, cls="cards")))
    return Markup("".join(sections))


def guide(site: Site, entry: Mapping[str, Any]) -> Markup:
    """Return the source guide's link, or the note that the jurisdiction needs one."""
    if entry["blocked_reason"]:
        return h("p", str(entry["blocked_reason"]), cls="card-note")
    if not entry["source_guide"]:
        return h(
            "p",
            h("span", "Needs a source guide", cls="badge"),
            " A source guide says where this jurisdiction publishes its law and how to cite "
            "it. It is written and reviewed before the first cell here.",
        )
    source = site.export.board["built_from"]
    link = (
        f"https://github.com/{source['repo']}/blob/{source['commit']}/{entry['folder']}/SOURCES.md"
    )
    return h("p", h("a", "Read its source guide", cls="more", href=link))


def publishers(entry: Mapping[str, Any]) -> Markup | None:
    """Return the approved publishers of the jurisdiction's law."""
    if not entry["publishers"]:
        return None
    items = [
        h(
            "li",
            h("span", str(publisher["name"])),
            h("span", ", ".join(publisher["domains"]), cls="mono"),
            None if publisher["official"] else h("span", "Secondary source", cls="badge"),
        )
        for publisher in entry["publishers"]
    ]
    return h("ul", items, cls="publishers")


def heading(entry: Mapping[str, Any]) -> tuple[Markup, str]:
    """Return a place's name with its own names for itself, and the ids it goes by."""
    native = [
        [" ", h("bdi", name["name"], lang=name["language"], cls="native")]
        for name in entry["native_names"]
        if name["name"] != entry["name"]
    ]
    ids = [str(entry["jurisdiction"]), KINDS[entry["kind"]]]
    if entry["wikidata"]:
        ids.append(f"Wikidata {entry['wikidata']}")
    return h("h1", str(entry["name"]), native, cls="display"), " · ".join(ids)


def rests_on(site: Site, place: str, link: Link, root: str) -> Markup:
    """Return one line under a step: the topic it comes from, and the articles that say it.

    An article's link leads to its text on the topic's page.
    """
    cell = site.export.cells[f"{place}:{link.topic}"]
    page_of = f"{root}cells/{place}/{link.topic}/"
    cites = cited(cell)
    articles = [
        [
            ", " if number else None,
            h(
                "a",
                article.label,
                href=f"{page_of}#{parts.source_id(cites[article.provision, article.version])}",
            ),
        ]
        for number, article in enumerate(link.articles)
    ]
    return h("p", h("a", str(cell["title"]), href=page_of), ": ", articles, cls="caption")


def summary(site: Site, place: str, root: str) -> Markup:
    """Return the place's plain-language summary, or nothing where it has none."""
    given = site.summaries.get(place)
    if given is None:
        return Markup("")
    steps = [
        h(
            "li",
            h("span", str(number), cls="label", aria_hidden="true"),
            h("p", step.text),
            [rests_on(site, place, link, root) for link in step.links],
        )
        for number, step in enumerate(given.steps, start=1)
    ]
    return h(
        "section",
        h("h2", given.title, cls="headline", id="summary-title"),
        h("ol", steps, cls="steps-list"),
        h("p", given.closing, cls="lede"),
        cls="summary",
        aria_labelledby="summary-title",
    )


def page(site: Site, entry: dict[str, Any]) -> Page:
    """Return the page of one jurisdiction."""
    jurisdiction = str(entry["jurisdiction"])
    path = path_of(jurisdiction) + "index.html"
    root = "../" * path.count("/")
    progress = entry["progress"]
    titles = {topic["topic"]: str(topic["title"]) for topic in site.export.board["topics"]}
    name, ids = heading(entry)
    invented = None
    if entry["invented"]:
        invented = h(
            "p",
            h("strong", "Invented law. "),
            f"{entry['name']} does not exist. Its law was written as a worked example, and it "
            "is on no map and in no count.",
            cls="invented",
            role="note",
        )
    content = fill(
        site.template("jurisdiction"),
        {
            "root": root,
            "invented": invented or Markup(""),
            "dot": place_dot(site, entry),
            "name": name,
            "ids": ids,
            "tabs": statutes.tabs(site, jurisdiction, root, health_page=False),
            "done": values.number(progress["count"]),
            "of": values.number(progress["of"]),
            "prompt": parts.prompt(
                site.base_url, site.export, jurisdiction, picker=False, joining=site.joining
            ),
            "summary": summary(site, jurisdiction, root),
            "world": world(entry["cells"], titles),
            "second_reading": SECOND_READING,
            "legend": legend({cell["state"] for cell in entry["cells"]}),
            "guide": guide(site, entry),
            "publishers": publishers(entry) or Markup(""),
            "groups": groups(site, entry, root),
            "data_note": parts.data_note(
                site.export,
                [("board.json, the entry for " + jurisdiction, "board.json")],
                root,
                f"The board, {entry['name']}",
            ),
        },
    )
    return Page(
        path=path,
        title=f"{entry['name']} · Open World Laws",
        description=(
            f"{entry['name']}: {progress['count']} of {progress['of']} topics done. "
            "Each topic is one cell: a rule beside the words it rests on."
        ),
        content=content,
        scripts=("place.js",),
        body_class="place-page",
    )


def pages(site: Site) -> Iterator[Page]:
    """Yield the page of each jurisdiction with law of its own, and its audit's if it has one."""
    for entry in site.export.board["jurisdictions"]:
        if entry["own_law"]:
            yield page(site, entry)
            audit = site.audits.get(entry["jurisdiction"])
            if audit is not None:
                yield statutes.page(site, audit, place_dot(site, entry), *heading(entry))
                yield from statutes.checked_pages(site, audit)
