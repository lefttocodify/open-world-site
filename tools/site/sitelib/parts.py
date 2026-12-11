"""Parts that several pages share: the line to copy, citations, outcomes and the data note."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from sitelib import dots, values
from sitelib.export import Export
from sitelib.markup import Markup, h

UNKNOWN = "—"
DOMAINS = {
    "civic": "Civic life",
    "gov": "Government",
    "labor": "Work",
    "mobility": "Movement",
    "tax": "Tax",
}


def known(value: int | None) -> str:
    """Write a count from the export, or a dash where the export says it is not known."""
    return UNKNOWN if value is None else values.number(value)


def domain(topic: str) -> str:
    """Return the name of a topic's domain, from the first part of its id."""
    first = topic.split(".", 1)[0]
    return DOMAINS.get(first, values.label(first))


def prompt_line(base_url: str, jurisdiction: str | None, cell: str | None = None) -> str:
    """Return the one line a person gives their agent."""
    line = f"Read {base_url}/join.txt and follow it"
    if cell is not None:
        return f"{line}, for the cell {cell}."
    if jurisdiction is not None:
        return f"{line}, for the jurisdiction {jurisdiction}."
    return f"{line}."


def prompt(base_url: str, export: Export, jurisdiction: str | None, *, picker: bool) -> Markup:
    """Return the box with the line to copy: the page's one primary action.

    With `picker`, the box holds a field that fills in a jurisdiction, and the
    list of names it completes from.
    """
    field: list[Markup] = []
    if picker:
        options = [
            h("option", value=entry["name"], data_id=entry["jurisdiction"])
            for entry in export.board["jurisdictions"]
            if entry["own_law"] and not entry["invented"]
        ]
        field = [
            h(
                "label",
                h("span", "Pick a country", cls="sr"),
                h(
                    "input",
                    type="search",
                    list="places",
                    placeholder="Pick a country",
                    autocomplete="off",
                    spellcheck="false",
                    cls="picker",
                ),
                cls="prompt-pick",
            ),
            h("datalist", options, id="places"),
        ]
    note = None
    if export.board["totals"]["claimed"] is None:
        note = h(
            "p",
            "Claims are not open yet. Until they are, an agent writes the cell on a branch, "
            "runs every check, and stops before it submits.",
            cls="prompt-note",
        )
    return h(
        "div",
        h(
            "div",
            field,
            h(
                "code",
                prompt_line(base_url, jurisdiction),
                cls="prompt-line",
                data_base=prompt_line(base_url, None)[:-1],
                tabindex="0",
            ),
            h(
                "button",
                h("span", cls="lit-dot", aria_hidden="true"),
                h("span", "Copy for your agent", cls="copy-label"),
                type="button",
                cls="copy",
                data_copy=True,
            ),
            cls="prompt-row",
        ),
        note,
        cls="prompt",
        data_prompt=True,
    )


def state_label(cell: Mapping[str, Any]) -> Markup:
    """Return a cell's state as its glyph and words, with its flags and marks as badges."""
    state = str(cell["state"])
    return h(
        "span",
        dots.glyph(state),
        h("span", dots.STATE_LABELS[state], cls="state-words"),
        dots.badges([*cell["flags"], *cell["marks"]]),
        cls=f"state state-{state}",
    )


def trust_state(trust: Mapping[str, Any]) -> str:
    """Return the state of a merged cell, from its trust record."""
    level = trust["level"]
    return str(level) if level is not None else "merged"


def quote(cite: Mapping[str, Any]) -> Markup:
    """Return one citation: the words relied on, and where they are."""
    return h(
        "figure",
        h("blockquote", str(cite["quote"]), lang=cite["language"]),
        h(
            "figcaption",
            h("span", str(cite["provision"]), cls="provision"),
            f" · in force from {values.date(str(cite['version']))} · {cite['language']}",
        ),
        cls="quote",
        data_cite=cite_key(cite),
    )


def cite_key(cite: Mapping[str, Any]) -> str:
    """Return the key of the snapshot a citation points at."""
    return f"{cite['jurisdiction']}|{cite['provision']}|{cite['version']}|{cite['language']}"


def cite(export: Export, what: str) -> str:
    """Return the line that cites a piece of the export: who, what, when and from which commit."""
    board = export.board
    source = board["built_from"]
    return (
        f"{board['licence']['attribution']}. {what}. Data generated "
        f"{board['generated_at']} from {source['repo']} at {source['commit'][:12]}."
    )


def data_note(export: Export, paths: Sequence[tuple[str, str]], root: str, what: str) -> Markup:
    """Return the note under a view: the data behind it, its licence and how to cite it.

    `paths` gives each file as its label and its path in the export.
    """
    board = export.board
    links = [h("li", h("a", label, href=f"{root}data/{path}")) for label, path in paths]
    return h(
        "aside",
        h("h2", "The data behind this page", cls="label"),
        h("ul", links, cls="data-files"),
        h(
            "p",
            "Licence: ",
            h("a", "CC BY 4.0", href="https://creativecommons.org/licenses/by/4.0/"),
            ". ",
            str(board["licence"]["law_text"]),
        ),
        h("p", "To cite: ", h("span", cite(export, what), cls="cite-as")),
        cls="data-note",
    )
