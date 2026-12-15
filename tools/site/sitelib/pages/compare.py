"""Compare: one topic asked of every jurisdiction, as a map, as charts of dots and as a table.

Only merged cells have answers. A cell with nothing merged is never drawn as an
answer: it stays an unlit dot on the map and a count in the coverage line. Amounts
in different units are never put on one scale.
"""

# The pages' words use the typographic apostrophe, which this rule takes for a slip.
# ruff: noqa: RUF001

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import groupby
from typing import Any

from sitelib import dots, parts, show, values
from sitelib.export import matrix_path
from sitelib.facets import Facet, Reading, choices, facets, read
from sitelib.markup import Markup, fill, h
from sitelib.shell import Page, Site
from sitelib.values import Context

STEPS = 5
"""How many columns of a distribution lie between two labels of its axis."""
MOST_SCALES = 4
MOST_CHARTS = 8
TICKS = 6
FEW_DATES = 3
"""A topic whose rules begin on this many dates or fewer gets a line and no timeline."""
NO_ANSWERS = ("undetermined", "no-rule", "delegated", "not-applicable")
NICE = (1.0, 2.0, 2.5, 5.0, 10.0)


@dataclass(frozen=True)
class Row:
    """One real jurisdiction's answer: its matrix row, its name and its readings by facet."""

    jurisdiction: str
    name: str
    row: Mapping[str, Any]
    readings: Mapping[str, Reading]


def nice(step: float) -> float:
    """Round a step up to 1, 2, 2.5 or 5 times a power of ten."""
    power = 10.0 ** math.floor(math.log10(step))
    return next(power * factor for factor in NICE if power * factor >= step * (1 - 1e-9))


def binning(amounts: Sequence[float]) -> tuple[float, float, int]:
    """Return the first value, the step and the number of columns for a row of amounts.

    The axis is labelled at round values, and each gap between two labels holds
    STEPS columns, so an answer sits within a tenth of a gap of its place.
    """
    low, high = min(amounts), max(amounts)
    if low == high:
        return low, 1.0, 1
    gap = nice((high - low) / (TICKS - 1))
    if all(amount == round(amount) for amount in amounts):
        gap = max(1.0, gap)
    first = math.floor(low / gap + 1e-9) * gap
    last = math.ceil(high / gap - 1e-9) * gap
    return first, gap / STEPS, round((last - first) / gap) * STEPS + 1


def tick(amount: float) -> str:
    """Write an axis value without a needless fraction."""
    return values.number(round(amount)) if amount == round(amount) else f"{amount:,.2f}".rstrip("0")


def point(row: Row, reading: Reading, root: str, **data: object) -> Markup:
    """Return one jurisdiction's dot in a chart: a link to its cell, named for a tooltip."""
    topic = str(row.row["cell"]).partition(":")[2]
    tip = f"{row.name} · {reading.text}"
    return h(
        "a",
        h("span", tip, cls="sr"),
        cls="pt",
        href=f"{root}cells/{row.jurisdiction}/{topic}/",
        data_id=row.jurisdiction,
        data_tip=tip,
        **data,
    )


def end_name(end: str, named: Sequence[tuple[str, str]]) -> Markup:
    """Return the words at one end of a distribution: who is lowest, or highest, and at what.

    A name is a record and not a sum. Where several share the end, the first is
    named and the others are said to be there.
    """
    name, answer = named[0]
    words = h(
        "span",
        h("b", name if len(named) == 1 else f"{name} and others"),
        h("span", answer),
        cls="dist-end-words",
    )
    return h("span", words, cls=f"dist-end dist-end-{end}")


def scale(rows: Sequence[Row], facet: Facet, unit: str, root: str) -> Markup:
    """Return one scale of a distribution: a column of dots at each value, on one axis."""
    measured = [
        (row, row.readings[facet.key])
        for row in rows
        if (m := row.readings[facet.key].measure) is not None and m.unit == unit
    ]
    amounts = [reading.measure.amount for _, reading in measured if reading.measure]
    low, step, count = binning(amounts)
    span = max(amounts) - min(amounts)
    columns: dict[int, list[Markup]] = {}
    for (row, reading), amount in sorted(
        zip(measured, amounts, strict=True), key=lambda item: (item[1], item[0][0].name)
    ):
        size = (amount - min(amounts)) / span if span else 1.0
        columns.setdefault(round((amount - low) / step), []).append(
            point(row, reading, root, data_m=f"{size:.3f}")
        )
    ends = {"low": min(amounts)} if not span else {"low": min(amounts), "high": max(amounts)}
    for end, extreme in ends.items():
        named = [
            (row.name, reading.text)
            for row, reading in measured
            if reading.measure and reading.measure.amount == extreme
        ]
        columns[round((extreme - low) / step)].append(end_name(end, sorted(named)))
    ticks = [
        h("span", tick(low + index * step), style=f"grid-column:{index + 1}")
        for index in range(0, count, STEPS)
    ]
    return h(
        "div",
        h(
            "div",
            [
                h("div", marks, cls="dist-col", style=f"grid-column:{index + 1}")
                for index, marks in sorted(columns.items())
            ],
            cls="dist-plot",
        ),
        h("div", ticks, cls="dist-axis", aria_hidden="true"),
        h("p", unit or "count", cls="dist-unit"),
        cls="dist",
        style=f"--bins:{count}",
    )


def no_answer_rows(rows: Sequence[Row], facet: Facet, root: str) -> list[Markup]:
    """Return a row of dots for each kind of no-answer that the facet's readings hold."""
    out = []
    for kind in NO_ANSWERS:
        held = [row for row in rows if row.readings[facet.key].kind == kind]
        if held:
            marks = [point(row, row.readings[facet.key], root, data_k=kind) for row in held]
            out.append(
                h(
                    "li",
                    h("span", values.OUTCOME_WORDS[kind], cls="group-name"),
                    h("span", marks, cls="group-dots"),
                    cls=f"group no-answer-row kind-{kind}",
                )
            )
    return out


def groups(rows: Sequence[Row], facet: Facet, root: str) -> Markup:
    """Return a facet's choices as rows of dots, in the order the topic declares them."""
    readings = [row.readings[facet.key] for row in rows]
    items = []
    for index, name in enumerate(choices(facet, readings)):
        marks = [
            point(row, row.readings[facet.key], root, data_c=index)
            for row in rows
            if row.readings[facet.key].choice == name
        ]
        items.append(
            h(
                "li",
                h("span", h("i", cls=f"shape shape-{index}"), name, cls="group-name"),
                h("span", marks, cls="group-dots"),
                cls="group",
            )
        )
    return h("ul", items, no_answer_rows(rows, facet, root), cls="groups")


def chart(rows: Sequence[Row], facet: Facet, root: str) -> Markup | None:
    """Return the chart that fits a facet, or None when its readings are neither kind.

    A quantity is drawn as a distribution, one scale for each unit, and a choice as
    groups. Readings that are no answer are drawn beside either, by kind.
    """
    readings = [row.readings[facet.key] for row in rows]
    units = sorted(
        {r.measure.unit for r in readings if r.measure is not None},
        key=lambda unit: -sum(1 for r in readings if r.measure and r.measure.unit == unit),
    )
    title = h("h3", facet.label, cls="chart-title")
    described = h("p", facet.description, cls="caption") if facet.description else None
    if units and len(units) <= MOST_SCALES:
        note = (
            "Each dot is one jurisdiction, placed at its answer. Dots stack where answers "
            "fall on the same step of the scale. Answers in different units are on separate "
            "scales, and a jurisdiction with no merged cell has no dot."
        )
        body = [scale(rows, facet, unit, root) for unit in units]
        rest = no_answer_rows(rows, facet, root)
        return h(
            "figure",
            title,
            described,
            body,
            h("ul", rest, cls="groups") if rest else None,
            h("figcaption", note),
            cls="chart",
            data_facet=facet.key,
            data_form="scale",
        )
    if units:
        return h(
            "figure",
            title,
            described,
            h(
                "p",
                f"These answers are in {len(units)} different units, and the site converts "
                "none of them, so they are not drawn on one scale. Read them in the table.",
            ),
            cls="chart chart-none",
        )
    if any(reading.choice is not None for reading in readings):
        note = (
            "Each dot is one jurisdiction, in the row of the answer its cell gives. The "
            "rows are in the order the topic defines, not by size. A jurisdiction with no "
            "merged cell has no dot."
        )
        return h(
            "figure",
            title,
            described,
            groups(rows, facet, root),
            h("figcaption", note),
            cls="chart",
            data_facet=facet.key,
            data_form="groups",
        )
    return None


def answers_map(site: Site, rows: Sequence[Row], root: str) -> Markup:
    """Return the map with one dot for each jurisdiction: marked by its outcome, or unlit."""
    answered = {row.jurisdiction: row for row in rows}
    links = []
    for entry in site.export.board["jurisdictions"]:
        if not entry["own_law"] or entry["invented"] or entry["kind"] != "iso-3166-1":
            continue
        column, row_number = site.tiles.place(entry["jurisdiction"])
        style = f"grid-area:{row_number + 1}/{column + 1}"
        row = answered.get(entry["jurisdiction"])
        if row is None:
            links.append(
                h(
                    "a",
                    h("i"),
                    h("span", f"{entry['name']}: no merged cell", cls="sr"),
                    cls="tile",
                    href=f"{root}jurisdictions/{entry['jurisdiction']}/",
                    style=style,
                    data_id=entry["jurisdiction"],
                    data_tip=f"{entry['name']} · no merged cell",
                )
            )
            continue
        kind = str(row.row["outcome"]["case"])
        topic = str(row.row["cell"]).partition(":")[2]
        links.append(
            h(
                "a",
                h("i"),
                h("span", f"{entry['name']}: {values.OUTCOME_WORDS[kind]}", cls="sr"),
                cls=f"tile has kind-{kind}",
                href=f"{root}cells/{entry['jurisdiction']}/{topic}/",
                style=style,
                data_id=entry["jurisdiction"],
                data_tip=f"{entry['name']} · {values.OUTCOME_WORDS[kind]}",
                data_kind=kind,
            )
        )
    return h(
        "nav",
        links,
        cls="world on-land world-answers",
        id="answers-map",
        aria_label="The answers on the map: one dot for each jurisdiction",
        style=f"--cols:{site.tiles.columns};--rows:{site.tiles.rows}",
    )


def table(
    site: Site, matrix: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], root: str
) -> Markup:
    """Return rows of a matrix as a table: a column for each top part of the answer."""
    context = Context.of(matrix["currencies"])
    columns = [facet for facet in facets(matrix["answer_type"]) if len(facet.path) <= 1]
    if any(len(facet.path) > 1 for facet in facets(matrix["answer_type"])):
        columns = top_facets(matrix["answer_type"])
    narrowed = matrix["answer_type"]["type"] == "narrowed"
    head = [h("th", "Jurisdiction", scope="col", data_sort="text")]
    head += [
        h("th", facet.label, scope="col", data_sort="value", title=facet.description or None)
        for facet in columns
    ]
    head += [h("th", "Read", scope="col", data_sort="value")]
    body = []
    named = [(str(site.export.jurisdiction(row["jurisdiction"])["name"]), row) for row in rows]
    for name, row in sorted(named, key=lambda pair: values.sort_key(pair[0])):
        topic = str(row["cell"]).partition(":")[2]
        cells = [
            h(
                "th",
                h("a", name, href=f"{root}cells/{row['jurisdiction']}/{topic}/"),
                scope="row",
                data_key=name,
            )
        ]
        for facet in columns:
            reading = read(row["outcome"], matrix["answer_type"], facet, context)
            key = f"{reading.measure.amount:020.4f}" if reading.measure else reading.text
            shown: Markup | str = reading.text
            part = f"-{facet.path[0]}" if facet.path and not narrowed else ""
            more = f"{root}cells/{row['jurisdiction']}/{topic}/#{show.ANCHOR}{part}"
            if reading.shape is not None:
                tree = show.folded(reading.value, reading.shape, more)
                if tree is not None:
                    shown = tree
                    key = " ".join(show.under(reading.value, reading.shape) or ())
            cells.append(
                h(
                    "td",
                    shown,
                    cls="no-answer-cell" if reading.kind != "value" else None,
                    data_key=key,
                )
            )
        state = parts.trust_state(row["trust"])
        cells.append(
            h(
                "td",
                dots.glyph(state),
                dots.STATE_SHORT[state],
                dots.badges(row["trust"]["flags"], rests_on=row["trust"].get("rests_on")),
                cls="read",
                data_key=str(dots.STATES.index(state)),
            )
        )
        body.append(h("tr", cells, data_id=row["jurisdiction"], data_kind=row["outcome"]["case"]))
    return h(
        "div",
        h("table", h("thead", h("tr", head)), h("tbody", body), cls="answers"),
        cls="table-wrap",
        tabindex="0",
        role="region",
        aria_label="The answers as a table",
    )


def said(matrix: Mapping[str, Any]) -> str:
    """Return what a topic's matrix file holds, for the line that cites it."""
    return (
        f"{matrix['title']} ({matrix['topic']}, version {matrix['topic_version']}), "
        f"asked for {matrix['as_of']}"
    )


def table_tools(site: Site, matrix: Mapping[str, Any], root: str) -> Markup:
    """Return what stands over the table: a place for its filter, its file and how to cite it."""
    path = matrix_path(str(matrix["topic"]), int(matrix["topic_version"]))
    return h(
        "div",
        h("span", data_table_filter=True),
        h("a", "Download this table (JSON)", href=f"{root}data/{path}", download=True, cls="more"),
        h("p", "To cite: ", h("span", parts.cite(site.export, said(matrix)), cls="cite-as")),
        cls="table-tools",
    )


def top_facets(answer_type: Mapping[str, Any]) -> list[Facet]:
    """Return one facet for each top field of an answer's shape, for the table's columns."""
    if answer_type["type"] == "structure" and not values.is_age(answer_type):
        return [
            Facet((field["key"],), field["shape"], field["description"])
            for field in answer_type["fields"]
        ]
    return [Facet((), answer_type, "")]


def versions(site: Site, rows: Sequence[Row], root: str) -> Markup | None:
    """Return when each jurisdiction's rule changed, where any rule has changed.

    The dates are the first days of the dated versions in each cell's rule. A few
    dates are said in a line, and more are drawn as a timeline. Neither says what
    a rule was on a date: the cell files carry no answer for each version.
    """
    starts: list[tuple[str, Row]] = []
    for row in rows:
        rule = site.export.cells[str(row.row["cell"])]["rule"]
        if len(rule) > 1:
            starts += [(version["in_force"]["start"], row) for version in rule]
    if not starts:
        return None
    days = sorted({day for day, _ in starts})
    if len(days) <= FEW_DATES:
        said = [values.date(day) for day in days]
        listed = said[0] if len(said) == 1 else f"{', '.join(said[:-1])} and {said[-1]}"
        return h(
            "p",
            h("b", "When the rule changed. "),
            f"The dated versions of these rules begin on {listed}. A cell’s page shows what "
            "each version says.",
            cls="chart-line",
        )
    by_year = groupby(sorted(starts, key=lambda item: (item[0], item[1].name)), lambda i: i[0][:4])
    columns = []
    for year, items in by_year:
        marks = [
            point(row, Reading("value", f"a version in force from {values.date(day)}"), root)
            for day, row in items
        ]
        columns.append(h("div", h("div", marks, cls="dist-col"), h("span", year), cls="year"))
    return h(
        "figure",
        h("h3", "When the rule changed", cls="chart-title"),
        h("div", columns, cls="timeline"),
        h(
            "figcaption",
            "Each dot is the first day of one dated version of one jurisdiction’s rule, for the "
            "rules that have more than one. It shows when the wording in force changed, not "
            "what changed, and only for the dates each cell covers.",
        ),
        cls="chart",
        data_form="timeline",
    )


def coverage(matrix: Mapping[str, Any]) -> Markup:
    """Return the coverage line: how much of the total the answers cover, as the export counts."""
    cover = matrix["coverage"]
    items = [
        (cover["covered"], "with an answer"),
        (cover["done"], "of those done"),
        (cover["open"], "open"),
        (cover["blocked"], "blocked"),
    ]
    if cover["other_versions"]:
        items.append((cover["other_versions"], "under another version"))
    return h(
        "dl",
        [h("div", h("dt", label), h("dd", values.number(count))) for count, label in items],
        cls="numbers",
    )


def page(site: Site, matrix: Mapping[str, Any]) -> Page:
    """Return the page that compares one topic."""
    topic, version = str(matrix["topic"]), int(matrix["topic_version"])
    path = f"compare/{topic}/index.html"
    root = "../" * path.count("/")
    context = Context.of(matrix["currencies"])
    parts_of_answer = facets(matrix["answer_type"])
    real = [row for row in matrix["rows"] if not row["invented"] and row["in_total"]]
    invented = [row for row in matrix["rows"] if row["invented"]]
    rows = [
        Row(
            row["jurisdiction"],
            site.export.jurisdiction(row["jurisdiction"])["name"],
            row,
            {
                f.key: read(row["outcome"], matrix["answer_type"], f, context)
                for f in parts_of_answer
            },
        )
        for row in real
        if row["jurisdiction"] in site.tiles.places
    ]
    charts = [c for f in parts_of_answer if (c := chart(rows, f, root)) is not None] if rows else []
    timeline = versions(site, rows, root) if rows else None
    if rows:
        answers = table(site, matrix, real, root)
    else:
        answers = h(
            "p",
            "No cell of this topic is merged for a real jurisdiction yet, so there is nothing "
            "to compare. Every dot on the map is open.",
            cls="lede empty",
        )
    example = None
    if invented:
        example = h(
            "section",
            h("h2", "The worked example", cls="headline"),
            h(
                "p",
                h("strong", "Invented law. "),
                "These rows are the answers of places that do not exist. They show the shape "
                "of an answer, and are in no count, chart or map.",
                cls="invented",
                role="note",
            ),
            table(site, matrix, invented, root),
            cls="compare-example",
        )
    content = fill(
        site.template("compare"),
        {
            "root": root,
            "topic": topic,
            "title": matrix["title"],
            "topic_version": version,
            "status": dots.badges([matrix["topic_status"]])
            if matrix["topic_status"] == "provisional"
            else Markup(""),
            "question": matrix["question"],
            "as_of": values.date(matrix["as_of"]),
            "coverage": coverage(matrix),
            "map": answers_map(site, rows, root),
            "charts": Markup("".join(charts[:MOST_CHARTS])),
            "timeline": timeline or Markup(""),
            "answers": answers,
            "table_tools": table_tools(site, matrix, root) if rows else Markup(""),
            "example": example or Markup(""),
            "data_note": parts.data_note(
                site.export,
                [(f"{topic}, version {version}: every answer", matrix_path(topic, version))],
                root,
                said(matrix),
            ),
        },
    )
    return Page(
        path=path,
        title=f"{matrix['title']}, compared · Open World Laws",
        description=(
            f"{matrix['question']} Every merged cell’s answer, as a map, a chart and a table."
        ),
        content=content,
        section="compare/",
        scripts=("compare.js",),
        body_class="compare-page",
    )


def index(site: Site) -> Page:
    """Return the page that lists every topic, by domain."""
    root = "../"
    sections = []
    for name, topics in groupby(
        site.export.board["topics"], key=lambda topic: parts.domain(topic["topic"])
    ):
        items = [
            h(
                "li",
                h(
                    "a",
                    h("span", topic["title"], cls="topic-title"),
                    h("span", topic["question"], cls="topic-question"),
                    h(
                        "span",
                        f"{values.number(topic['done'])} of {values.number(topic['cells'])} done"
                        f" · {values.number(topic['merged'])} merged",
                        cls="topic-count",
                    ),
                    href=f"{root}compare/{topic['topic']}/",
                ),
            )
            for topic in topics
        ]
        sections.append(h("section", h("h2", name, cls="label"), h("ul", items, cls="topic-links")))
    content = fill(site.template("compare-index"), {"sections": Markup("".join(sections))})
    return Page(
        path="compare/index.html",
        title="Compare · Open World Laws",
        description=(
            "One question, asked of every jurisdiction: each topic as a map, a chart and a table."
        ),
        content=content,
        section="compare/",
        body_class="compare-index",
    )


def pages(site: Site) -> Iterator[Page]:
    """Yield the list of topics, and the comparison of each topic at its newest version."""
    yield index(site)
    for topic in site.export.board["topics"]:
        key = (topic["topic"], topic["topic_version"])
        if key in site.export.matrices:
            yield page(site, site.export.matrices[key])
