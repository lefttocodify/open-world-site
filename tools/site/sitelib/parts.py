"""Parts that several pages share: the line to copy, citations, outcomes and the data note."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from sitelib import dots, join, values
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


def follow(export: Export) -> str:
    """Return where to follow the project: the laws repository, on GitHub."""
    return f"https://github.com/{export.board['built_from']['repo']}"


def prompt_action(export: Export, joining: str) -> Markup:
    """Return the page's one primary action, beside the line.

    While joining is closed there is nothing for an agent to do with the line, so
    the action is to follow the pilot, and the line stays to be read.
    """
    dot = h("span", cls="lit-dot", aria_hidden="true")
    if joining == join.CLOSED:
        return h(
            "a",
            dot,
            h("span", "Follow the pilot", cls="copy-label"),
            cls="copy follow",
            href=follow(export),
        )
    return h(
        "button",
        dot,
        h("span", "Copy for your agent", cls="copy-label"),
        type="button",
        cls="copy",
        data_copy=True,
    )


def prompt_note(export: Export, joining: str) -> Markup | None:
    """Return what stands under the line: where joining stands, in words.

    An open site has nothing to say there, whatever the board counts. A count of
    claims that the export does not give is a number the pages do not show, and
    says nothing about whether a cell can be claimed.
    """
    if joining == join.CLOSED:
        return h(
            "p",
            h("span", cls="legend-ring", aria_hidden="true"),
            h(
                "span",
                h("strong", join.PILOT),
                f" {join.PILOT_MEANS} This is the line you will give your agent then.",
            ),
            cls="prompt-state",
        )
    if joining == join.INVITED:
        return h(
            "p",
            f"{join.BY_INVITATION} ",
            h("a", "Follow the project on GitHub", href=follow(export)),
            cls="prompt-note",
        )
    return None


def prompt(
    base_url: str, export: Export, jurisdiction: str | None, *, picker: bool, joining: str
) -> Markup:
    """Return the box with the line for an agent, and the page's one primary action.

    With `picker`, the box holds a field that fills in a jurisdiction, and the
    list of names it completes from. `joining` is the state the site is built in:
    it decides the action beside the line and the words under it.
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
            prompt_action(export, joining),
            cls="prompt-row",
        ),
        prompt_note(export, joining),
        cls="prompt" if joining != join.CLOSED else "prompt prompt-closed",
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


def since(cite: Mapping[str, Any], sources: Sequence[Mapping[str, Any]]) -> str:
    """Return the words before a citation's day, from the source of its cell that it cites.

    A citation does not say what its source is. The source is found by the snapshot's
    key, and a wording from a first publication is not said to be in force from its day.
    """
    key = cite_key(cite)
    first = any(item.get("first_published") and cite_key(item) == key for item in sources)
    return "version of" if first else "in force from"


def quote(cite: Mapping[str, Any], sources: Sequence[Mapping[str, Any]]) -> Markup:
    """Return one citation of a cell with these sources: the words relied on, and where they are."""
    return h(
        "figure",
        h("blockquote", str(cite["quote"]), lang=cite["language"]),
        h(
            "figcaption",
            h("span", str(cite["provision"]), cls="provision"),
            f" · {since(cite, sources)} {values.date(str(cite['version']))} · {cite['language']}",
        ),
        cls="quote",
        data_cite=cite_key(cite),
    )


def cite_key(cite: Mapping[str, Any]) -> str:
    """Return the key of the snapshot a citation points at."""
    return f"{cite['jurisdiction']}|{cite['provision']}|{cite['version']}|{cite['language']}"


def source_id(cite: Mapping[str, Any]) -> str:
    """Return the id that the snapshot a citation points at has on its cell's page."""
    return "source-" + re.sub(r"[^A-Za-z0-9]+", "-", cite_key(cite))


def covers(period: Mapping[str, Any], day: str) -> bool:
    """Say whether a period of dates holds a day."""
    return bool(period["start"] <= day and (period["stop"] is None or day <= period["stop"]))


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
