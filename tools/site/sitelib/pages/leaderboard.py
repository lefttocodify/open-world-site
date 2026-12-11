"""The Leaderboard page: places by topics done, and the newest records of merged cells.

Nothing here is added up. A place's row shows the export's own `progress`, and
its cells drawn one by one in their states. The feed lists the ledger's entries
that the cell files carry. Credit for people is not in the data yet, and the page
says so in place of a table.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sitelib import dots, parts, values
from sitelib.markup import Markup, fill, h
from sitelib.pages.jurisdiction import path_of
from sitelib.shell import Page, Site

SECTION = "leaderboard/"
PLACES_SHOWN = 30
FEED_SHOWN = 60
ROLE_WORDS = {
    "author": "wrote",
    "reviewer": "read again",
    "refresher": "refreshed",
    "fixer": "fixed",
    "importer": "imported",
    "transcriber": "transcribed",
    "expert": "reviewed as an expert",
    "second-model": "wrote the second model's cases for",
}
"""What each role of the cell contract did, as the feed says it."""
NO_RECORD = "No record of a merged cell is in the data yet."
"""What the feed says of merged cells whose files carry no entry of the ledger."""


def empty(title: str, *words: object) -> Markup:
    """Return the box that stands where a list has nothing to show yet."""
    return h("div", h("p", title, cls="empty-title"), [h("p", line) for line in words], cls="empty")


def strip(entry: Mapping[str, Any]) -> Markup:
    """Return a place's cells as a row of small dots, each in the colour of its state."""
    return h(
        "span",
        [h("i", cls=f"s-{cell['state']}") for cell in entry["cells"] if cell["in_total"]],
        cls="lead-strip",
        aria_hidden="true",
    )


def merged(totals: Mapping[str, Any]) -> Markup | None:
    """Return the board's own counts of merged cells, where it carries them.

    They are optional in the contract, and are never worked out here: a board
    without them gets no line. The line stands over the list of places, so a
    board with no such place says it in the words of the empty list instead.
    """
    cells, with_cells = totals.get("merged_cells"), totals["jurisdictions"].get("with_merged_cells")
    if cells is None or with_cells is None:
        return None
    return h(
        "p",
        f"{values.plural(cells, 'cell')} merged, in {values.plural(with_cells, 'jurisdiction')}.",
        cls="lead-merged",
    )


def places(site: Site, root: str) -> Markup:
    """Return the places that have a merged cell, the ones with most topics done first."""
    started = [
        entry
        for entry in site.export.board["jurisdictions"]
        if not entry["invented"] and entry["own_law"] and dots.standing(entry)[0] != "unlit"
    ]
    if not started:
        return empty(
            "No place has a merged cell yet.",
            "The first places to light will be listed here, each with its cells drawn one by "
            "one. Until then the map is the whole board.",
            h("a", "See the map", cls="more", href=root),
        )
    started.sort(
        key=lambda entry: (
            -entry["progress"]["count"],
            -(entry.get("merged_cells") or 0),
            values.sort_key(str(entry["name"])),
        )
    )
    rows = []
    for index, entry in enumerate(started[:PLACES_SHOWN]):
        progress = entry["progress"]
        classes, style = dots.place_look(entry, index / PLACES_SHOWN, 0.5, 1)
        cells = entry.get("merged_cells")
        rows.append(
            h(
                "li",
                h("span", str(index + 1), cls="lead-rank"),
                h("span", h("i"), cls=f"lead-dot {classes}", style=style, aria_hidden="true"),
                h(
                    "a",
                    str(entry["name"]),
                    cls="lead-name",
                    href=f"{root}{path_of(entry['jurisdiction'])}",
                ),
                strip(entry),
                h(
                    "span",
                    f"{progress['count']} of {progress['of']} done",
                    f" · {cells} merged" if cells is not None else None,
                    cls="lead-count",
                ),
            )
        )
    more = None
    if len(started) > PLACES_SHOWN:
        more = h("p", h("a", "Every place, on the map", cls="more", href=root))
    said = merged(site.export.board["totals"])
    return Markup((said or "") + h("ol", rows, cls="lead-list") + (more or ""))


def feed(site: Site, root: str) -> Markup:
    """Return the newest entries of the ledger that the cell files of real places carry.

    A cell can be merged before the ledger holds an entry for it, so the page tells
    a board with no cell of a real place from one whose cells have no record yet.
    An entry that was withdrawn, after a maintainer reverted its merge, no longer
    stands and is not listed: the cell's own page shows it, marked as withdrawn.
    """
    real = [cell for cell in site.export.cells.values() if not cell["invented"]]
    if not real:
        return empty(
            "No cell of a real place has been merged yet.",
            "When the first one is, its record appears here: who wrote it, with which agent "
            "and model, and who read it again.",
            h("a", "See a finished cell, with invented law", cls="more", href=f"{root}about/"),
        )
    events = []
    for cell in real:
        place = site.export.jurisdiction(cell["jurisdiction"])
        for entry in cell["contributors"]:
            if entry["withdrawn"] is None:
                events.append((str(entry["date"]), str(cell["cell"]), entry, cell, place))
    if not events:
        return empty(
            NO_RECORD,
            "The ledger keeps who wrote each cell, with which agent and model, and who read "
            "it again. When the data files carry its entries, they are listed here.",
        )
    events.sort(key=lambda event: (event[0], event[1]), reverse=True)
    rows = []
    for date, _, entry, cell, place in events[:FEED_SHOWN]:
        role = str(entry["role"])
        who = str(entry["account"]["login"] or "removed account")
        tools = " · ".join(str(x) for x in (entry["agent"], entry["model"]) if x)
        rows.append(
            h(
                "li",
                h("time", values.date(date), datetime=date),
                dots.glyph(parts.trust_state(cell["trust"])),
                h(
                    "span",
                    h("b", who),
                    f" {ROLE_WORDS.get(role, values.words(role))} ",
                    h(
                        "a",
                        f"{cell['title']} in {place['name']}",
                        href=f"{root}cells/{cell['jurisdiction']}/{cell['topic']}/",
                    ),
                    cls="feed-says",
                ),
                h("span", tools, cls="feed-tools") if tools else None,
            )
        )
    return h("ol", rows, cls="feed-list")


def page(site: Site) -> Page:
    """Return the Leaderboard page."""
    root = "../"
    content = fill(
        site.template("leaderboard"),
        {
            "generated": values.date(str(site.export.board["generated_at"])[:10]),
            "places": places(site, root),
            "feed": feed(site, root),
        },
    )
    return Page(
        path="leaderboard/index.html",
        title="Leaderboard · Open World Laws",
        description=(
            "The places with the most topics done, and the newest records of merged cells, "
            "as the data files give them."
        ),
        content=content,
        section=SECTION,
        body_class="leaderboard-page",
    )
