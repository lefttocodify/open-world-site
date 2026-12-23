"""The About page: one cell followed from the text of a law to its answer, and how to write in.

The walk-through's own sentences are in the template. What it shows beside them
comes from one cell's data file, Zedland's minimum wage, which is invented and
labelled so. Where an export does not hold that cell, the steps stand without
what they show.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sitelib import dots, parts, shell, show, values
from sitelib.markup import Markup, fill, h
from sitelib.pages import cell as cells
from sitelib.shell import Page, Site
from sitelib.values import Context

SECTION = "about/"
EXAMPLE = "ZZ:labor.minimum-wage"
NONE = Markup("")
LEVELS = ("merged", "L1", "L2", "L3")


def shown(title: str, *content: object, link: str | None = None) -> Markup:
    """Return what a step shows from the worked example, labelled as invented."""
    more = h("p", h("a", "See the whole cell", cls="more", href=link)) if link else None
    return h(
        "figure",
        h("figcaption", "Worked example · invented law · ", title, cls="label"),
        content,
        more,
        cls="walk-shows",
    )


def in_force_then(cell: Mapping[str, Any]) -> Mapping[str, Any] | None:
    """Return the version of the rule that was in force on the day of the cell's answer."""
    for version in cell["rule"]:
        if cells.covers(version["in_force"], cell["answer"]["as_of"]):
            return dict(version)
    return None


def source_text(cell: Mapping[str, Any], cite: Mapping[str, Any]) -> Markup | None:
    """Return the text of the snapshot a citation quotes, with the quoted words marked."""
    for item in cell["sources"]:
        if parts.cite_key(item) == parts.cite_key(cite):
            return h(
                "div",
                cells.marked(str(item["text"]), [str(cite["quote"])]),
                cls="source-text",
                lang=item["language"],
            )
    return None


def exhibits(site: Site, root: str) -> dict[str, Markup]:
    """Return what each step shows, from the worked example's data file."""
    empty = dict.fromkeys(("question", "text", "rule", "case", "answer"), NONE)
    cell = site.export.cells.get(EXAMPLE)
    version = in_force_then(cell) if cell else None
    if cell is None or version is None or not version["general"]["basis"]:
        return empty
    place = site.export.jurisdiction(cell["jurisdiction"])
    link = f"{root}cells/{cell['jurisdiction']}/{cell['topic']}/"
    general = version["general"]
    cite = general["basis"][0]
    found = dict(empty)
    found["question"] = shown(
        "the question",
        h("p", str(cell["question"]), cls="walk-question"),
        h("p", f"{cell['cell']} · {cell['title']} in {place['name']}", cls="caption"),
    )
    text = source_text(cell, cite)
    if text is not None:
        found["text"] = shown(
            "the text",
            text,
            h(
                "p",
                h("span", str(cite["provision"]), cls="provision"),
                f" · {parts.since(cite, cell['sources'])} "
                f"{values.date(str(cite['version']))} · {cite['language']}",
                cls="caption mono",
            ),
        )
    left = [
        h(
            "div",
            h("p", f"Left to a person: “{point['standard']}”", cls="label"),
            h("p", str(point["note"])),
            parts.quote(point["cite"], cell["sources"]),
            cls="walk-human",
        )
        for point in cell["human_points"][:1]
    ]
    found["rule"] = shown(
        "the rule",
        h(
            "div",
            h("p", "The general rule", cls="label"),
            h("p", str(general["summary"]), cls="branch-summary"),
            parts.quote(cite, cell["sources"]),
            cls="walk-branch",
        ),
        left,
    )
    if cell["cases"]:
        case = cell["cases"][0]
        found["case"] = shown(
            "a case",
            h("p", str(case["doc"]), cls="case-doc"),
            h("pre", h("code", str(case["statement"])), tabindex="0"),
            h("p", values.plural(len(cell["cases"]), "case"), " in this cell", cls="caption"),
        )
    answer = cell["answer"]
    context = Context.of(cell["currencies"])
    found["answer"] = shown(
        "the answer",
        h(
            "div",
            show.outcome(answer["outcome"], cell["answer_type"], context),
            cls=f"answer-value answer-{answer['outcome']['case']}",
        ),
        h(
            "p",
            f"Evaluated for {values.date(answer['as_of'])} by running the encoding. "
            f"The branch that gave it: {answer['branch']}.",
            cls="caption",
        ),
        link=link,
    )
    return found


def levels() -> Markup:
    """Return the marks of a merged cell, each with its name and what it means.

    The note of `L2` is followed by who its second reading is by: another
    account, or a maintainer's own with another model.
    """
    rows = [
        h(
            "li",
            dots.glyph(state),
            h("span", dots.STATE_LABELS[state], cls="state-words"),
            h(
                "span",
                cells.LEVEL_NOTES[state],
                f" {cells.SECOND_READING}" if state == "L2" else None,
                cls="level-note",
            ),
        )
        for state in LEVELS
    ]
    return h("ul", rows, cls="walk-shows walk-levels")


def page(site: Site) -> Page:
    """Return the About page."""
    root = "../"
    shows = exhibits(site, root)
    invented = NONE
    if shows["question"]:
        invented = h(
            "p",
            h("strong", "The example is invented. "),
            "Zedland does not exist. Its law was written to show what a cell holds, so that "
            "nothing on this page can be mistaken for a real law.",
            cls="invented",
        )
    repo = site.export.board["built_from"]["repo"]
    content = fill(
        site.template("about"),
        {
            "invented": invented,
            "glyph_open": dots.glyph("open"),
            "glyph_merged": dots.glyph("merged"),
            "glyph_l1": dots.glyph("L1"),
            "glyph_l2": dots.glyph("L2"),
            "shows_question": shows["question"],
            "shows_text": shows["text"],
            "shows_rule": shows["rule"],
            "shows_case": shows["case"],
            "shows_answer": shows["answer"],
            "levels": levels(),
            "notice": site.export.board["notice"],
            "disclaimer_link": f"https://github.com/{repo}/blob/main/DISCLAIMER.md",
            "contact": shell.contact(),
        },
    )
    return Page(
        path="about/index.html",
        title="About · Open World Laws",
        description=(
            "How a written law becomes a cell: the words it rests on, the rule beside them, "
            "what the kernel checks and what it does not, and what the levels mean."
        ),
        content=content,
        section=SECTION,
        body_class="about-page",
    )
