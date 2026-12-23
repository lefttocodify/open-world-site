"""A cell's page: the rule beside the quotes it rests on, rendered from the data alone."""

# The pages' words use the typographic apostrophe, which this rule takes for a slip.
# ruff: noqa: RUF001

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from sitelib import dots, markdown, parts, show, values
from sitelib.export import cell_path
from sitelib.markup import Markup, escape, fill, h, web_link
from sitelib.shell import Page, Site
from sitelib.values import Context

LEVEL_NOTES = {
    "merged": "Merged. The ledger that records levels is not kept yet, so this cell has no level.",
    "L1": "Read once. Lean’s kernel checked its cases, and one reader read the text. "
    "Treat it as a draft.",
    "L2": "Two readers read the text independently, and Lean’s kernel checked its cases. "
    "That makes a cell done.",
    "L3": "A named expert in this jurisdiction reviewed it. That review is an extra: a cell "
    "is done at two independent readings.",
}
"""What each level means. A cell is done at L2, and nothing waits for an expert's review."""
SECOND_READING = (
    "The second reading is by an account that did not write the cell or, from a maintainer’s "
    "own account, by a model other than the one that wrote it."
)
"""Who the second reading of `L2` is by. About and the legend of a place's page say it."""
READ_TWICE = (
    "The text was read twice, independently, and Lean’s kernel checked its cases. That makes "
    "a cell done."
)
"""The note of `L2` where the export says that the level rests on a dual-model reading.

It says done in the words of `LEVEL_NOTES`: such a cell is as done as any other.
"""
BY_A_MODEL = (
    "The second reading is by a second model, run from a maintainer’s own account. It is a "
    "different model from the one that wrote the cell. No reader from another account has "
    "read this cell yet."
)
"""What follows that note: whose the second reading is, and whose it is not yet."""
HELD_BACK = "This one is not counted as done while it is partial, disputed or under re-review."
"""What follows the note of a cell at L2 or L3 that the export says is not done.

The words are the contract's: `done` is at L2 or above, and not partial,
disputed or under re-review. The export's own `done` decides, and no flag is
read here.
"""
BADGE_NOTES = {
    "partial": "Part of the answer is a gap or a missing fact.",
    "stale": "Its review period has run out.",
    "disputed": "A dispute about it is open.",
    "restricted-source": "A text it cites may not be copied here.",
    "under-re-review": "It is being read again.",
    "checklist-behind": "A newer version of its topic is defined.",
    "provisional": "The topic’s definition may still change.",
    "dual-model": "A second model checked it, not a second person.",
}
REVIEW_NOTES = {
    "cross-read": "An account that did not write the cell read it. A level comes from the "
    "ledger alone.",
    "dual-model": "A second model read the cell, run from its author’s own account. That is "
    "not a second reader, and it gives no level.",
}
"""What each kind of review is, of a file that does not say what its level rests on.

Such a file was written before a dual-model reading could give a level, and it
is shown as it was then.
"""
MODEL_MARK = "A second model read this revision of the cell."
"""What the mark `dual-model` means in a file that says what its level rests on."""
MODEL_READ = "A second model read the cell, run from the account of one of its writers."
"""What a dual-model reading is, in such a file. What follows it is what the ledger says."""
RAISED = "This is the reading that raised the cell to L2."
"""Of the reading the cell's level rests on."""
COUNTS_TOO = "This reading counts for L2 as well."
"""Of a reading that raises the revision the cell stands at, where the level rests on another."""
RAISED_EARLIER = "It raised revision {read} to L2, and the cell has been changed since."
"""Of a reading that raises a revision the cell no longer stands at."""
NO_LEVEL = (
    "It gives no level: that takes a maintainer’s own account and a model other than the one "
    "that wrote the cell."
)
"""Of a reading that the ledger says does not raise its revision."""
RAISED_ROW = "Raised its revision to L2"
"""The badge of the ledger's entry for a reading that raises the revision it read."""
NO_REVIEW = "No review of this cell is merged yet."
ANY_REVISION = "A review is listed once it is merged, whichever revision of the cell it read."
FIRST_PUBLISHED = (
    "From the gazette’s first publication, with any correction of errors; "
    "the publisher’s record lists no later change naming the provision."
)
"""The label of a wording that the text mirror took from its gazette's first publication.

The words are the contract's, and are true of a wording as the gazette printed it and
of one put together with a correction of errors. Such a wording is not said to be the
one in force on a day: a change by a norm that does not name the provision is not shown.
"""
TIERS = {
    "official": "Official text",
    "official-transcribed": "Official scan, typed out and read again",
    "secondary": "Secondary source",
}


def in_force(period: Mapping[str, Any]) -> str:
    """Write a period of dates in words."""
    start = values.date(period["start"])
    if period["stop"] is None:
        return f"from {start}"
    return f"from {start} to {values.date(period['stop'])}"


def covers(period: Mapping[str, Any], day: str) -> bool:
    """Say whether a period of dates holds a day."""
    return bool(period["start"] <= day and (period["stop"] is None or day <= period["stop"]))


def answer(cell: Mapping[str, Any], context: Context) -> Markup:
    """Return the cell's answer to the standard question."""
    given = cell["answer"]
    return h(
        "div",
        show.outcome(given["outcome"], cell["answer_type"], context, show.ANCHOR),
        cls=f"answer-value answer-{given['outcome']['case']}",
        id=show.ANCHOR,
    )


def reading(cell: Mapping[str, Any]) -> Mapping[str, Any] | None:
    """Return the ledger's entry for the cell's dual-model reading, where the file says which.

    A review names no entry of the ledger, and an entry names no review. So the
    two are matched only where no other match can be made: the cell lists one
    dual-model reading, and one second model's entry stands.
    """
    listed = [review for review in cell["reviews"] if review["kind"] == "dual-model"]
    standing = [
        entry
        for entry in cell["contributors"]
        if entry["role"] == "second-model" and entry["withdrawn"] is None
    ]
    if len(listed) != 1 or len(standing) != 1:
        return None
    found: Mapping[str, Any] = standing[0]
    return found


def model_read(cell: Mapping[str, Any]) -> str:
    """Say what a dual-model reading is, and what the ledger says it did for the cell's level.

    Whether a reading raises the revision it read is the ledger's `raises`, and
    what the level rests on is the export's `rests_on`: nothing is worked out
    here. Where the ledger has not decided, or the file does not say which
    entry is the reading's, the line says what the reading is and no more.
    """
    entry = reading(cell)
    raises = entry.get("raises") if entry is not None else None
    if entry is None or raises is None:
        return MODEL_READ
    record = cell["trust"]
    if not raises:
        return f"{MODEL_READ} {NO_LEVEL}"
    if entry["revision"] != record["revision"]:
        return f"{MODEL_READ} {RAISED_EARLIER.format(read=entry['revision'])}"
    if record["rests_on"] is None:
        return MODEL_READ
    return f"{MODEL_READ} {RAISED if record['rests_on'] == 'dual-model' else COUNTS_TOO}"


def reviews(cell: Mapping[str, Any]) -> list[Markup]:
    """Return each review of the cell with what its kind means, or say that it has none.

    A review is a badge and a sentence beside the flags and the marks. It is never
    the cell's state: a level is the ledger's. In a file that says what its level
    rests on, the line of a dual-model reading says what the ledger says of it.
    """
    if not cell["reviews"]:
        return [h("li", NO_REVIEW)]
    notes = dict(REVIEW_NOTES)
    if "rests_on" in cell["trust"]:
        notes["dual-model"] = model_read(cell)
    return [
        h(
            "li",
            h("span", dots.REVIEW_LABELS[review["kind"]], cls=f"badge review-{review['kind']}"),
            f" Review {review['number']}. {notes[review['kind']]}",
        )
        for review in cell["reviews"]
    ]


def trust(cell: Mapping[str, Any]) -> Markup:
    """Return where the cell stands: its level, each flag and mark, and each review.

    What the level rests on is the export's `rests_on`. At `L2` on a dual-model
    reading the label is that of `L2`, and the note says done as for any cell at
    `L2`, then whose the second reading is. A file without the key is shown as
    it was before the key.
    """
    record = cell["trust"]
    state = parts.trust_state(record)
    badge_notes = dict(BADGE_NOTES)
    if "rests_on" in record:
        badge_notes["dual-model"] = MODEL_MARK
    notes = [
        h(
            "li",
            h("span", dots.FLAG_LABELS[name], cls=f"badge badge-{name}"),
            " ",
            badge_notes[name],
        )
        for name in [*record["flags"], *record["marks"]]
    ]
    notes += reviews(cell)
    facts = []
    if record["source_tier"] is not None:
        facts.append(("Lowest source tier", TIERS[record["source_tier"]]))
    if record["last_checked"] is not None:
        facts.append(("Last checked", values.date(record["last_checked"][:10])))
    if record["review_due"] is not None:
        facts.append(("Review due", values.date(record["review_due"])))
    facts.append(("Covers", in_force(cell["covers"])))
    held_back = state in ("L2", "L3") and not record["done"]
    by_a_model = state == "L2" and record.get("rests_on") == "dual-model"
    return h(
        "div",
        h(
            "p",
            dots.glyph(state),
            h("span", dots.STATE_LABELS[state], cls="state-words"),
            cls=f"trust-level state-{state}",
        ),
        h(
            "p",
            READ_TWICE if by_a_model else LEVEL_NOTES[state],
            f" {HELD_BACK}" if held_back else None,
        ),
        h("p", BY_A_MODEL) if by_a_model else None,
        h("ul", notes, cls="badge-notes"),
        h("p", ANY_REVISION, cls="caption") if cell["reviews"] else None,
        h("dl", [h("div", h("dt", name), h("dd", fact)) for name, fact in facts], cls="facts"),
    )


def branch(
    role: str,
    item: Mapping[str, Any],
    fired: bool,
    precedence: Sequence[Mapping[str, Any]],
    sources: Sequence[Mapping[str, Any]],
) -> Markup:
    """Return one branch: what it says on the left, and what it rests on on the right.

    `sources` are the cell's, which say how each quote's day is captioned.
    """
    rests: list[Markup] = [parts.quote(cite, sources) for cite in item["basis"]]
    if item["searched"]:
        rests.append(
            h(
                "div",
                h("p", "No text says anything on this. It rests on these searches:", cls="label"),
                h("ul", [h("li", term) for term in item["searched"]]),
                cls="searched",
            )
        )
    wins = [
        h(
            "p",
            f"Prevails over “{rule['over']}”, as the text says:",
            [parts.quote(c, sources) for c in rule["basis"]],
        )
        for rule in precedence
        if rule["prevails"] == item["name"]
    ]
    return h(
        "div",
        h(
            "div",
            h("p", role, cls="label"),
            h("p", str(item["summary"]), cls="branch-summary"),
            h("p", h("code", str(item["name"])), cls="branch-name"),
            h("p", "This branch gave the answer above.", cls="fired") if fired else None,
            wins,
            cls="branch-says",
        ),
        h("div", rests, cls="branch-rests"),
        cls="branch fired" if fired else "branch",
    )


def rule(cell: Mapping[str, Any]) -> Markup:
    """Return the rule: each dated version, its general branch and its exceptions."""
    asked = cell["answer"]["as_of"]
    versions = []
    for version in cell["rule"]:
        current = covers(version["in_force"], asked)
        fired = cell["answer"]["branch"] if current else None
        rows = [
            branch(
                "The general rule",
                version["general"],
                fired == version["general"]["name"],
                [],
                cell["sources"],
            )
        ]
        rows += [
            branch("Exception", item, fired == item["name"], version["precedence"], cell["sources"])
            for item in version["exceptions"]
        ]
        versions.append(
            h(
                "section",
                h(
                    "h3",
                    f"In force {in_force(version['in_force'])}",
                    h("span", "in force on the day of the answer", cls="badge")
                    if current
                    else None,
                    cls="version-title",
                ),
                rows,
                cls="version current" if current else "version",
            )
        )
    return h("div", versions, cls="versions")


def human(cell: Mapping[str, Any]) -> Markup:
    """Return the points the encoding leaves to a person, or nothing when it leaves none."""
    points = cell["human_points"]
    if not points:
        return Markup("")
    items = [
        h(
            "li",
            h("p", "“", str(point["standard"]), "”", cls="standard"),
            h("p", str(point["note"])),
            parts.quote(point["cite"], cell["sources"]),
            h("p", "In the branch ", h("code", str(point["branch"])), cls="caption"),
        )
        for point in points
    ]
    return h(
        "section",
        h("h2", "Left to a person", cls="headline", id="human-title"),
        h(
            "p",
            "The text leaves these points to a person’s judgment. The encoding names each one "
            "and does not choose a reading.",
            cls="lede",
        ),
        h("ul", items, cls="human-points"),
        cls="human",
        aria_labelledby="human-title",
    )


def cases(cell: Mapping[str, Any]) -> Markup:
    """Return the worked examples: each a theorem the kernel checked."""
    items = []
    for case in cell["cases"]:
        origin = "by the author" if case["origin"] == "author" else f"from review {case['review']}"
        items.append(
            h(
                "li",
                h("p", str(case["doc"]), cls="case-doc"),
                h("pre", h("code", str(case["statement"])), tabindex="0"),
                h(
                    "p",
                    h("code", str(case["theorem"]).rsplit(".", 1)[-1]),
                    f" · {origin}",
                    cls="caption",
                ),
            )
        )
    return h("ol", items, cls="case-list")


def marked(text: str, quotes: Sequence[str]) -> Markup:
    """Return a text with each quote marked where it is found, runs of white space apart."""
    spans: list[tuple[int, int]] = []
    for quote in quotes:
        pattern = r"\s+".join(re.escape(word) for word in quote.split())
        found = re.search(pattern, text) if pattern else None
        if found:
            spans.append(found.span())
    out: list[str] = []
    last = 0
    for start, stop in sorted(spans):
        if start < last:
            continue
        out.append(escape(text[last:start]))
        out.append(h("mark", text[start:stop]))
        last = stop
    out.append(escape(text[last:]))
    return Markup("".join(out))


def quotes_of(cell: Mapping[str, Any]) -> dict[str, list[str]]:
    """Return the quotes the cell's rule and human points cite, by the snapshot they cite."""
    found: dict[str, list[str]] = {}
    cites = [point["cite"] for point in cell["human_points"]]
    for version in cell["rule"]:
        for item in (version["general"], *version["exceptions"], *version["precedence"]):
            cites.extend(item["basis"])
    for cite in cites:
        found.setdefault(parts.cite_key(cite), []).append(str(cite["quote"]))
    return found


def source(item: Mapping[str, Any], quotes: Sequence[str]) -> Markup:
    """Return one cited snapshot: what it is, where it came from, and its text with the quotes.

    A provision may have no title, as an article of a constitution has none. It is
    then headed by its id, which is not said a second time under the heading. A
    wording from the gazette's first publication carries its label under where it came
    from, and gives the day of its version without saying that it was in force from it.
    """
    first = bool(item.get("first_published"))
    since = "Version of" if first else "In force from"
    provision = h("span", str(item["provision"]), cls="provision")
    titled = item["title"] is not None
    facts = [
        values.label(item["rank"]),
        values.label(item["status"]),
        TIERS[item["tier"]],
        "Authentic text" if item["authentic"] else "Informative text, not authentic",
        f"Retrieved {values.date(item['retrieved'])}",
        f"Terms: {item['licence']}",
    ]
    if item["text"] is None:
        body = h("p", "The publisher’s terms do not allow a copy here. Read it at the publisher.")
    else:
        body = h(
            "details",
            h("summary", "Read the text, with the words relied on marked"),
            h("div", marked(item["text"], quotes), cls="source-text", lang=item["language"]),
        )
    return h(
        "li",
        h("h3", str(item["title"]) if titled else provision),
        h(
            "p",
            [provision, " · "] if titled else None,
            f"{since} {values.date(item['version'])} · {item['language']} · ",
            str(item["publisher"]),
            cls="source-where",
        ),
        h("p", FIRST_PUBLISHED, cls="caption first-published") if first else None,
        h("p", " · ".join(facts), cls="caption"),
        h("p", web_link("The official page", item["url"], cls="more", rel="noopener")),
        body,
        cls="source",
        id="source-" + re.sub(r"[^A-Za-z0-9]+", "-", parts.cite_key(item)),
    )


def asked(facts: Any) -> str:  # noqa: ANN401
    """Say which facts the question was asked with: the topic's standard ones, where it has any."""
    if not facts:
        return "Asked as the topic states the question, which takes no facts."
    return f"Asked with the topic’s standard facts: {show.plain(facts)}."


def sources(cell: Mapping[str, Any]) -> Markup:
    """Return every snapshot the cell cites, or say that it rests on searches alone."""
    if not cell["sources"]:
        return h("p", "This cell cites no text: it rests on searches alone.", cls="lede")
    quotes = quotes_of(cell)
    return h(
        "ul",
        [source(item, quotes.get(parts.cite_key(item), [])) for item in cell["sources"]],
        cls="source-list",
    )


def notes(cell: Mapping[str, Any]) -> Markup:
    """Return the author's notes, labelled as the author's, or nothing when there are none."""
    if cell["notes"] is None:
        return Markup("")
    return h(
        "section",
        h("h2", "The author’s notes", cls="headline", id="notes-title"),
        h(
            "p",
            "Written by the cell’s author, as reading notes. They are not part of the rule, "
            "and no check reads them.",
            cls="lede",
        ),
        h("div", markdown.render(cell["notes"]), cls="notes-body"),
        cls="notes",
        aria_labelledby="notes-title",
    )


def record(cell: Mapping[str, Any]) -> Markup:
    """Return the ledger's entries for the cell, or say that none is recorded yet.

    An entry that was withdrawn, after a maintainer reverted the merge that made
    it, stays in the list and says so, with the day. The entry of a dual-model
    reading that stands says so where the ledger's `raises` says that it raises
    the revision it read.
    """
    if not cell["contributors"]:
        return h(
            "p",
            "Nothing is recorded yet. Credit is kept in the ledger, and the data files do not "
            "carry its entries yet.",
            cls="lede",
        )
    rows = [
        h(
            "tr",
            h(
                "td",
                values.label(entry["role"]),
                h("span", "Withdrawn", cls="badge") if entry["withdrawn"] else None,
                h("span", RAISED_ROW, cls="badge")
                if entry.get("raises") and not entry["withdrawn"]
                else None,
            ),
            h("td", str(entry["account"]["login"] or "removed account")),
            h("td", " · ".join(str(x) for x in (entry["agent"], entry["model"]) if x) or "—"),
            h("td", f"revision {entry['revision']}"),
            h(
                "td",
                values.date(entry["date"]),
                f", withdrawn {values.date(entry['withdrawn']['date'])}"
                if entry["withdrawn"]
                else None,
            ),
        )
        for entry in cell["contributors"]
    ]
    head = h(
        "tr",
        [
            h("th", name, scope="col")
            for name in ("Role", "Account", "Agent and model", "Revision", "Merged")
        ],
    )
    return h("div", h("table", h("thead", head), h("tbody", rows)), cls="table-wrap")


def page(site: Site, cell: Mapping[str, Any]) -> Page:
    """Return the page of one cell."""
    jurisdiction, topic = str(cell["jurisdiction"]), str(cell["topic"])
    path = f"cells/{jurisdiction}/{topic}/index.html"
    root = "../" * path.count("/")
    place = site.export.jurisdiction(jurisdiction)
    context = Context.of(cell["currencies"])
    invented = None
    if cell["invented"]:
        invented = h(
            "p",
            h("strong", "Invented law. "),
            f"{place['name']} does not exist, and neither do the texts quoted here. This cell "
            "is a worked example.",
            cls="invented",
            role="note",
        )
    given = cell["answer"]
    content = fill(
        site.template("cell"),
        {
            "place_link": f"{root}jurisdictions/{jurisdiction}/",
            "place": place["name"],
            "invented": invented or Markup(""),
            "cell_id": cell["cell"],
            "title": cell["title"],
            "topic_version": cell["topic_version"],
            "question": cell["question"],
            "as_of": values.date(given["as_of"]),
            "answer": answer(cell, context),
            "asked": asked(given["standard_facts"]),
            "trust": trust(cell),
            "rule": rule(cell),
            "human": human(cell),
            "cases": cases(cell),
            "sources": sources(cell),
            "notes": notes(cell),
            "record": record(cell),
            "data_note": parts.data_note(
                site.export,
                [
                    (f"{cell['cell']}, the cell", cell_path(str(cell["cell"]))),
                    (
                        f"{topic}, every jurisdiction’s answer",
                        f"matrix/{topic}/{cell['topic_version']}.json",
                    ),
                ],
                root,
                f"{cell['cell']}, {cell['title']}",
            ),
        },
    )
    return Page(
        path=path,
        title=f"{cell['title']} in {place['name']} · Open World Laws",
        description=(
            f"{cell['question']} The rule in {place['name']}, beside the words it rests on."
        ),
        content=content,
        section="",
        scripts=("cell.js",),
        body_class="cell-page",
    )


def pages(site: Site) -> Iterator[Page]:
    """Yield the page of every merged cell."""
    for cell in site.export.cells.values():
        yield page(site, cell)
