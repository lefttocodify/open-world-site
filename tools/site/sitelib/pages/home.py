"""The home page: the count, the line for an agent, the world of dots and the audits."""

# The pages' words use the typographic apostrophe, which this rule takes for a slip.
# ruff: noqa: RUF001

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sitelib import checking, dots, join, parts, values
from sitelib.health import CANDIDATE, CONFIRMED, WITHDRAWN, Audit
from sitelib.markup import Markup, fill, h
from sitelib.pages import statutes
from sitelib.shell import Page, Site

MARK_VIEW = "30 30 452 452"
MARK_LIT = 2.0
SCALE_STEPS = 5
TOPICS_SHOWN = 6


def on_map(site: Site) -> list[dict[str, Any]]:
    """Return the jurisdictions the map shows: real ones with law of their own, with a tile."""
    return [
        entry
        for entry in site.export.board["jurisdictions"]
        if entry["own_law"] and not entry["invented"] and entry["kind"] == "iso-3166-1"
    ]


def live_mark(done: int, cells: int) -> Markup:
    """Return the logo's mark with as many dots lit as the share of the board that is done.

    The dots light in the order of the logo's curve, deepest under it first, and
    the logo's own lit dots carry a ring, so the figure shows how far the board is
    from the picture in the logo.
    """
    marked = sorted(dots.mark_cells(), key=lambda cell: -cell[2])
    step = 2 * dots.MARK_RADIUS / dots.MARK_ACROSS
    worth = len(marked) * done / cells if cells else 0.0
    circles = []
    for index, (x, y, depth) in enumerate(marked):
        share = max(0.0, min(1.0, worth - index))
        if share > 0:
            radius = step * (dots.STARTED_RADIUS + (dots.LIT_RADIUS - dots.STARTED_RADIUS) * share)
            circles.append(h("circle", cx=f"{x:.1f}", cy=f"{y:.1f}", r=f"{radius:.1f}", cls="on"))
            continue
        if depth > MARK_LIT:
            circles.append(
                h("circle", cx=f"{x:.1f}", cy=f"{y:.1f}", r=f"{step * 0.36:.1f}", cls="to-come")
            )
        circles.append(
            h("circle", cx=f"{x:.1f}", cy=f"{y:.1f}", r=f"{step * dots.UNLIT_RADIUS:.1f}")
        )
    gradient = h(
        "linearGradient",
        h("stop", offset="0", stop_color="#7A35D6"),
        h("stop", offset=".45", stop_color="#E0409F"),
        h("stop", offset=".75", stop_color="#FF7A59"),
        id="lit",
        gradientUnits="userSpaceOnUse",
        x1=60,
        y1=470,
        x2=470,
        y2=120,
    )
    return h(
        "svg",
        h("defs", gradient),
        circles,
        cls="live-mark",
        viewBox=MARK_VIEW,
        role="img",
        aria_label=f"The mark, with {values.number(done)} of {values.number(cells)} cells lit",
    )


def scale() -> Markup:
    """Return the legend's scale: dots from unlit to fully lit."""
    steps = []
    for index in range(SCALE_STEPS):
        share = index / (SCALE_STEPS - 1)
        radius = dots.lit_radius(index, SCALE_STEPS - 1)
        style = f"--rad:{radius}"
        if index:
            style += ";" + dots.lit_style(0.1 + 0.8 * share, 0.9 - 0.7 * share, 0.05)
        steps.append(h("i", cls="on" if index else None, style=style))
    return h("span", steps, cls="legend-scale", aria_hidden="true")


HERO_LINES = {
    join.CLOSED: "The first country is being written now.",
    join.INVITED: "Point your agent at a country.",
    join.OPEN: "Point your agent at a country.",
}
"""The second line of the headline, by the state of joining."""
EXAMPLE_LINES = {
    False: "See a finished cell before the first real one lands.",
    True: "See a finished cell, with invented law.",
}
"""The heading of the worked example, by whether the export holds a cell of a real place."""


def stage_count(places: Mapping[str, Any]) -> str:
    """Return the export's counts of places, for the line under the map.

    A board that counts the places with merged cells has that count said first.
    A board written before that count was added says the other two.
    """
    merged = places.get("with_merged_cells")
    said = [] if merged is None else [f"{values.number(merged)} with merged cells"]
    said.append(f"{values.number(places['started'])} started")
    said.append(f"{values.number(places['completed'])} complete")
    return " · ".join(said)


def numbers(totals: dict[str, Any]) -> Markup:
    """Return the board's counts, each as the export gives it."""
    places = totals["jurisdictions"]
    rows = [
        (parts.known(totals["today"]["landed"]), "landed today"),
        (parts.known(totals["claimed"]), "claimed now"),
        (parts.known(totals["review_backlog"]["waiting"]), "waiting for a second reading"),
        (parts.known(totals["human_points"]), "points left to a person"),
        (
            values.number(places["started"]),
            f"of {values.number(places['in_total'])} jurisdictions started",
        ),
    ]
    if totals.get("merged_cells") is not None:
        merged = totals["merged_cells"]
        rows.insert(1, (values.number(merged), "cell merged" if merged == 1 else "cells merged"))
    return h(
        "dl",
        [h("div", h("dt", label), h("dd", figure)) for figure, label in rows],
        cls="numbers",
    )


def example(site: Site, root: str) -> Markup:
    """Return the band that shows the worked example, when the export holds one.

    The example is of invented law, so it is labelled as that and is outside the
    map and every count.
    """
    invented = [e for e in site.export.board["jurisdictions"] if e["invented"]]
    if not invented:
        return Markup("")
    links = [
        h("li", h("a", f"{entry['name']}", href=f"{root}jurisdictions/{entry['jurisdiction']}/"))
        for entry in invented
    ]
    landed = any(not cell["invented"] for cell in site.export.cells.values())
    return h(
        "section",
        h("p", "Worked example · invented law", cls="label"),
        h("h2", EXAMPLE_LINES[landed], cls="headline"),
        h(
            "p",
            "Zedland and its city, Harbour City, do not exist. Their law was invented to show "
            "what a cell holds: the rule, the quote it rests on, the cases the kernel checked "
            "and the points left to a person. They are on no map and in no count.",
            cls="lede",
        ),
        h("ul", links, cls="example-links"),
        cls="example",
        aria_label="The worked example",
    )


def audited(site: Site, audit: Audit, root: str) -> Markup:
    """Return the section that shows one audit and invites a visitor to check its findings.

    Every number is one the audit's summary gives. A finding is called what it is,
    something a program read, and an unchecked one is called unchecked.
    """
    place = audit.tag.place
    name = site.export.jurisdiction(place)["name"]
    collection, found = audit.summary["collection"], audit.summary["findings"]
    by_state = found["by_state"]
    title = f"audit-{place.replace('/', '-').lower()}"
    says = " ".join(statutes.CHECKS[c["check"]][1] for c in statutes.published(found["by_check"]))
    rest = [f"{values.number(by_state[s])} {statutes.STATES[s][0]}" for s in (CONFIRMED, WITHDRAWN)]
    return h(
        "section",
        h(
            "div",
            h(
                "h2",
                f"A program read {name}’s laws. ",
                h("em", "It needs readers." if by_state[CANDIDATE] else "Readers checked it."),
                id=title,
                cls="display",
            ),
            h(
                "div",
                h(
                    "p",
                    f"It read {values.number(collection['norms_parsed'])} of the "
                    f"{values.number(collection['norms'])} laws in the collection, and wrote down "
                    f"what it found. Each finding says one thing. {says}",
                ),
                h(
                    "p",
                    "A program can misread, so each one waits for a reader. A finding is not a "
                    "mistake in the law, and never says that a law is invalid.",
                ),
                cls="audit-says",
            ),
            cls="audit-head",
        ),
        statutes.field(by_state, found["total"]),
        h(
            "div",
            h("p", values.number(by_state[CANDIDATE]), cls="tally-number"),
            h(
                "div",
                h("p", "findings not checked yet", cls="tally-label"),
                h("p", " · ".join(rest), cls="tally-sub"),
            ),
            h(
                "div",
                h("p", statutes.key(statutes.scale(found["total"])), cls="caption"),
                h("a", "Open the findings", cls="more", href=root + statutes.path_of(place)),
                cls="audit-more",
            ),
            cls="audit-count",
        ),
        checking.invitation(audit, site.checking),
        h(
            "p",
            f"A batch of checked findings {checking.EARNS[site.checking]} points, "
            "fewer than a cell, on ",
            h("a", "the same leaderboard", href=f"{root}leaderboard/"),
            ". ",
            str(audit.summary["notice"]),
            cls="caption audit-notice",
        ),
        cls="audit health",
        aria_labelledby=title,
    )


def topics(site: Site, root: str) -> Markup:
    """Return a few topics as links to their comparisons."""
    items = [
        h(
            "li",
            h(
                "a",
                h("span", topic["title"], cls="topic-title"),
                h("span", topic["question"], cls="topic-question"),
                href=f"{root}compare/{topic['topic']}/",
            ),
        )
        for topic in site.export.board["topics"][:TOPICS_SHOWN]
    ]
    return h("ul", items, cls="topic-links")


def unknown_note(totals: dict[str, Any], joining: str) -> Markup:
    """Return the words under the counts that say what a dash stands for, or nothing.

    While joining is not open, a dash is a count that begins when claims open. On
    an open site that would say claims are closed, so the words there say only
    that the data does not give the count.
    """
    if totals["claimed"] is not None and totals["today"]["landed"] is not None:
        return Markup("")
    if joining == join.OPEN:
        return h("p", f"{parts.UNKNOWN} is a count that the data does not give yet.", cls="caption")
    return h(
        "p",
        f"{parts.UNKNOWN} is not recorded yet: these counts begin when claims open "
        "and the ledger of merged cells is kept.",
        cls="caption",
    )


def page(site: Site) -> Page:
    """Return the home page."""
    root = "./"
    board = site.export.board
    totals = board["totals"]
    done, cells = totals["done"], totals["cells"]
    content = fill(
        site.template("home"),
        {
            "root": root,
            "eyebrow": f"The board on {values.date(totals['today']['date'])}",
            "left": values.number(totals["left"]),
            "done": values.number(done),
            "cells": values.number(cells),
            "jurisdictions": values.number(totals["jurisdictions"]["in_total"]),
            "hero_line": HERO_LINES[site.joining],
            "prompt": parts.prompt(
                site.base_url, site.export, None, picker=True, joining=site.joining
            ),
            "world": dots.world_map(on_map(site), site.tiles, root, "map"),
            "scale": scale(),
            "stage_count": stage_count(totals["jurisdictions"]),
            "audits": [audited(site, audit, root) for audit in site.audits.values()],
            "mark": live_mark(done, cells),
            "numbers": numbers(totals),
            "unknown_note": unknown_note(totals, site.joining),
            "glyph_open": dots.glyph("open"),
            "glyph_l1": dots.glyph("L1"),
            "glyph_l2": dots.glyph("L2"),
            "example": example(site, root),
            "topics": topics(site, root),
        },
    )
    return Page(
        path="index.html",
        title="Open World Laws: the world’s written law, in Lean 4",
        description=(
            f"{values.number(totals['left'])} cells left to codify. One topic in one "
            "jurisdiction at a time, each rule beside the words it rests on."
        ),
        content=content,
        scripts=("world.js", "statutes.js") if site.audits else ("world.js",),
        body_class=f"home joining-{site.joining}",
    )
