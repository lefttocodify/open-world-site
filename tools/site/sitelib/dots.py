"""The site's dot language, taken from the logo's own geometry.

The logo is a world drawn as a grid of dots: an unlit dot is small, a lit one is
large, and the lit dots share one gradient that runs from the lower left of the
figure to its upper right. Every figure of dots on the site follows those three
rules, so that the map reads as the logo come alive. The site draws a lit dot
larger than the logo does, up to almost the whole grid step, so that what is done
is seen from across the room.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Mapping, Sequence
from typing import Any

from sitelib.markup import Markup, h
from sitelib.tilemap import Tiles

UNLIT_RADIUS = 0.16
LIT_RADIUS = 0.47
STARTED_RADIUS = 0.3
"""The radius of a dot whose share is just above nothing: lit, and visibly so. A
place with merged cells and none done is a ring of this radius."""

STARTED_WORDS = (
    ("merged", "Merged, level not recorded yet"),
    ("L1", "Merged, waiting for a second reading"),
    ("L2", "Merged, not done yet"),
    ("L3", "Merged, not done yet"),
)
"""What a ring says, by the first of these states that a cell of the place has."""
STARTED_PLAIN = "Merged cells, none done yet"
"""What a ring says where the board counts merged cells and no cell's state says more."""

# The lit gradient on a light page: violet, magenta, orange, as (offset, red, green, blue).
STOPS = ((0.0, 0x7A, 0x35, 0xD6), (0.45, 0xE0, 0x40, 0x9F), (0.75, 0xFF, 0x7A, 0x59))
# The gradient's axis in the logo's 512 box, as shares of the box: from the lower
# left, (60, 470), to the upper right, (470, 120).
AXIS_FROM = (60 / 512, 470 / 512)
AXIS_TO = (470 / 512, 120 / 512)

# The logo's mark: a round grid of 11 dots across on a 512 box, and its curve.
MARK_BOX = 512
MARK_ACROSS = 11
MARK_RADIUS = 214
MARK_EDGE = 0.35
MARK_CURVE = 4.4

STATES = ("open", "blocked", "merged", "L1", "L2", "L3")
STATE_LABELS = {
    "open": "Open",
    "blocked": "Blocked",
    "merged": "Merged, level not recorded yet",
    "L1": "L1 · Kernel-checked, single reading",
    "L2": "L2 · Kernel-checked, two independent readings",
    "L3": "L3 · Reviewed by a named expert",
}
STATE_SHORT = {
    "open": "Open",
    "blocked": "Blocked",
    "merged": "Merged",
    "L1": "L1",
    "L2": "L2",
    "L3": "L3",
}
FLAG_LABELS = {
    "partial": "Partial",
    "stale": "Stale",
    "disputed": "Disputed",
    "restricted-source": "Restricted source",
    "under-re-review": "Under re-review",
    "checklist-behind": "Checklist behind",
    "provisional": "Provisional",
    "dual-model": "Dual-model",
}
REVIEW_LABELS = {
    "cross-read": "Cross-read",
    "dual-model": "Dual-model reading",
}
"""The kinds of review a cell file lists. A kind is a badge, and never a state or a level."""
RESTS_LABELS = {
    "dual-model": "Second reading by a model",
}
"""What stands beside a level for what it rests on, `rests_on` in the data, where words must say it.

A level that rests on a dual-model reading is the same level, and the cell as
done as any other. The badge says that its second reading is a second model's,
and no reader's from another account. A cross-read and an expert's review are
what the labels of `L2` and `L3` say already, so they get no badge.
"""


def colour(position: float) -> str:
    """Return the lit gradient's colour at a position from 0 to 1, as a hex colour."""
    position = max(0.0, min(1.0, position))
    for (start, *low), (stop, *high) in itertools.pairwise(STOPS):
        if position <= stop:
            share = (position - start) / (stop - start)
            mixed = [round(a + (b - a) * share) for a, b in zip(low, high, strict=True)]
            return "#{:02X}{:02X}{:02X}".format(*mixed)
    return "#{:02X}{:02X}{:02X}".format(*STOPS[-1][1:])


def along(x: float, y: float) -> float:
    """Return how far along the gradient's axis a point of a figure is, from 0 to 1.

    The point is given as shares of the figure's width and height, from its top left.
    """
    dx, dy = AXIS_TO[0] - AXIS_FROM[0], AXIS_TO[1] - AXIS_FROM[1]
    return ((x - AXIS_FROM[0]) * dx + (y - AXIS_FROM[1]) * dy) / (dx * dx + dy * dy)


def lit_style(x: float, y: float, reach: float) -> str:
    """Return the two colours a lit dot shows, from its place in its figure.

    `reach` is the dot's radius as a share of the figure, so that the dot holds its
    own short piece of the one gradient.
    """
    middle = along(x, y)
    span = reach * 0.9
    return f"--c0:{colour(middle - span)};--c1:{colour(middle + span)}"


def lit_radius(count: int, of: int) -> float:
    """Return a dot's radius, as a share of the grid step, for a count done out of a total."""
    if of <= 0 or count <= 0:
        return UNLIT_RADIUS
    share = min(1.0, count / of)
    return round(STARTED_RADIUS + (LIT_RADIUS - STARTED_RADIUS) * share, 3)


def standing(entry: Mapping[str, Any]) -> tuple[str, str | None]:
    """Return how a jurisdiction's dot is drawn, and the words a ring carries.

    The dot is `lit` once a cell is done, `started` while it has merged cells and
    none done, and `unlit` otherwise. Whether it has merged cells is the board's
    `merged_cells`, and on a board written before that count, the cells' states.
    The words of a ring always come from the states.
    """
    if entry["progress"]["count"] > 0:
        return "lit", None
    merged = entry.get("merged_cells")
    if merged == 0:
        return "unlit", None
    states = {cell["state"] for cell in entry["cells"]}
    for state, words in STARTED_WORDS:
        if state in states:
            return "started", words
    return ("unlit", None) if merged is None else ("started", STARTED_PLAIN)


def place_look(entry: Mapping[str, Any], x: float, y: float, across: int) -> tuple[str, str]:
    """Return the classes and the style of a jurisdiction's dot, at a place in its figure."""
    progress = entry["progress"]
    drawn, _ = standing(entry)
    if drawn == "unlit":
        return "tile", f"--rad:{UNLIT_RADIUS}"
    radius = lit_radius(progress["count"], progress["of"]) if drawn == "lit" else STARTED_RADIUS
    return f"tile {drawn}", f"--rad:{radius};{lit_style(x, y, radius / across)}"


def sprite() -> Markup:
    """Return the glyphs of the six states, as symbols for `glyph` to use."""
    ring = {"cx": 12, "cy": 12, "r": 7.7, "fill": "none", "stroke_width": 1.9}
    symbols = [
        h("symbol", h("circle", cx=12, cy=12, r=3.6), id="dot-open", viewBox="0 0 24 24"),
        h(
            "symbol",
            h("circle", cx=12, cy=12, r=5, fill="none", stroke_width=1.7),
            h("path", d="M7.2 16.8 16.8 7.2", stroke_width=1.7, stroke_linecap="round"),
            id="dot-blocked",
            viewBox="0 0 24 24",
        ),
        h(
            "symbol",
            h("circle", **{**ring, "stroke_dasharray": "2.6 2.24"}),
            id="dot-merged",
            viewBox="0 0 24 24",
        ),
        h("symbol", h("circle", **ring), id="dot-L1", viewBox="0 0 24 24"),
        h(
            "symbol",
            h("circle", **ring),
            h("circle", cx=12, cy=12, r=4.1, stroke="none"),
            id="dot-L2",
            viewBox="0 0 24 24",
        ),
        h(
            "symbol",
            h("circle", cx=12, cy=12, r=8.64, stroke="none"),
            id="dot-L3",
            viewBox="0 0 24 24",
        ),
    ]
    return h("svg", symbols, cls="sprite", aria_hidden="true", width=0, height=0)


def glyph(state: str, **attributes: object) -> Markup:
    """Return the glyph of a state. It is decoration: its label is written beside it."""
    return h(
        "svg",
        h("use", href=f"#dot-{state}"),
        cls=f"glyph glyph-{state}",
        viewBox="0 0 24 24",
        aria_hidden="true",
        **attributes,
    )


def badges(
    names: Sequence[str],
    reviews: Sequence[Mapping[str, Any]] = (),
    rests_on: str | None = None,
) -> Markup:
    """Return flags and marks as small badges, and after them each kind of review a cell has.

    A kind is shown once, however many reviews of it the cell has. The mark
    `dual-model` is the ledger's word for the same reading, so a cell that carries
    it gets no second badge for that kind.

    `rests_on` is what the export says the cell's level rests on. Where words must
    say it, its badge comes first, beside the level. It stands for the reading the
    level rests on, so neither the mark nor the kind of that reading is said again.
    """
    names = list(names)
    kinds = dict.fromkeys(str(review["kind"]) for review in reviews)
    rests = RESTS_LABELS.get(rests_on or "")
    if rests is not None and rests_on in names:
        names.remove(rests_on)
    if rests is not None or "dual-model" in names:
        kinds.pop("dual-model", None)
    return h(
        "span",
        h("span", rests, cls=f"badge rests-{rests_on}") if rests is not None else None,
        [h("span", FLAG_LABELS.get(n, n), cls=f"badge badge-{n}") for n in names],
        [h("span", REVIEW_LABELS[kind], cls=f"badge review-{kind}") for kind in kinds],
        cls="badges",
    )


def world_map(
    jurisdictions: Sequence[Mapping[str, Any]], tiles: Tiles, root: str, name: str
) -> Markup:
    """Return the world of dots: one link for each jurisdiction, placed on the tile map.

    Each dot's radius says what share of the jurisdiction's cells are done, and a
    lit dot takes its colours from its place on the map, as in the logo. A place
    with merged cells and none done is a ring. `merged_cells`, the export's count of a
    place's merged cells, is shown where a board carries it and never worked out here.
    """
    links = []
    for entry in jurisdictions:
        column, row = tiles.place(entry["jurisdiction"])
        progress = entry["progress"]
        x, y = (column + 0.5) / tiles.columns, (row + 0.5) / tiles.rows
        classes, look = place_look(entry, x, y, tiles.columns)
        _, words = standing(entry)
        said = f"{entry['name']}: {progress['count']} of {progress['of']} done"
        native = next(
            (n["name"] for n in entry["native_names"] if n["name"] != entry["name"]), None
        )
        links.append(
            h(
                "a",
                h("i"),
                h("span", f"{said}. {words}" if words else said, cls="sr"),
                cls=classes,
                href=f"{root}jurisdictions/{entry['jurisdiction']}/",
                style=f"grid-area:{row + 1}/{column + 1};{look}",
                data_id=entry["jurisdiction"],
                data_name=entry["name"],
                data_native=native,
                data_done=progress["count"],
                data_of=progress["of"],
                data_state=words,
                data_merged=entry.get("merged_cells"),
            )
        )
    return h(
        "nav",
        links,
        cls="world on-land",
        id=name,
        aria_label="The map: one dot for each jurisdiction",
        style=f"--cols:{tiles.columns};--rows:{tiles.rows}",
    )


def disc(count: int) -> list[tuple[int, int]]:
    """Return places for a number of dots on a square grid, packed into a round world.

    The places are those of the grid nearest its middle, in reading order, as
    columns and rows from 0.
    """
    reach = math.ceil(math.sqrt(count)) + 1
    points = sorted(
        ((column, row) for column in range(-reach, reach + 1) for row in range(-reach, reach + 1)),
        key=lambda p: ((p[0] - 0.01) ** 2 + (p[1] - 0.02) ** 2, p[1], p[0]),
    )[:count]
    left = min(column for column, _ in points)
    top = min(row for _, row in points)
    return sorted(
        ((column - left, row - top) for column, row in points), key=lambda p: (p[1], p[0])
    )


def mark_cells() -> list[tuple[float, float, float]]:
    """Return the dots of the logo's mark: x and y on its 512 box, and depth under its curve.

    The geometry is the brand kit's: a round grid of 11 dots across with a world
    radius of 214, and the curve y = 392 - 330 * (e^(4.4 t) - 1) / (e^4.4 - 1). A dot
    is lit in the logo when its depth is more than 2.
    """
    step = 2 * MARK_RADIUS / MARK_ACROSS
    middle = MARK_BOX / 2
    cells = []
    for i in range(MARK_ACROSS):
        for j in range(MARK_ACROSS):
            x = middle - MARK_RADIUS + step * (i + 0.5)
            y = middle - MARK_RADIUS + step * (j + 0.5)
            if math.hypot(x - middle, y - middle) > MARK_RADIUS - step * MARK_EDGE:
                continue
            t = (x - 30) / 452
            curve = 392 - 330 * (math.exp(MARK_CURVE * t) - 1) / (math.exp(MARK_CURVE) - 1)
            cells.append((x, y, y - curve))
    return cells
