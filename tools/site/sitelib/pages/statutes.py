"""The "Statute health" tab of a place's page: the audit of its whole law collection.

A program read every law of the place and wrote down what it found. This page
shows what it read, how many findings it published and in which state, how they
split by whether they hold today, a few of them to open and read, every one that
someone has checked, and the checks whose findings are held back. Every number is
one that the audit's summary gives, and none is added up here.

The words are careful about one thing above all. A finding is what a program
read. It is not a mistake in a law, and not a statement that a law is invalid.

A place without a published audit has no such page, and its own page no tab.
"""

from __future__ import annotations

import itertools
import urllib.parse
from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from sitelib import checking, dots, health, values
from sitelib.health import CANDIDATE, CONFIRMED, WITHDRAWN, Audit
from sitelib.markup import Markup, fill, h, web_link
from sitelib.shell import Page, Site, root_of

FOLDER = "statute-health/"
CHECKED = "checked/"
SAMPLE = 8
"""How many unchecked findings the tab shows."""
NEWEST = 20
"""How many checked findings the tab shows. With more, they have pages of their own."""
ON_A_PAGE = 60
"""How many checked findings one of those pages shows, which keeps it inside the page budget."""
MOST_DOTS = 400
"""The most dots a field of findings has, which sets what one dot stands for."""
PIN = ("repo", "commit")
"""The keys that name the texts a run read."""

CHECKS = {
    "reference-to-repealed": (
        "Cites something repealed",
        "A provision cites a law, or a part of a law, that its publisher marks as repealed.",
    ),
    "reference-to-nothing": (
        "Cites something that is not there",
        "A provision cites a part of a law that the program did not find in that law.",
    ),
    "impossible-dates": (
        "Dates that cannot be",
        "A text ends before it starts, or changes a law that was not published yet.",
    ),
    "duplicate-numbering": (
        "Two parts with one number",
        "Two parts of one law carry the same number at the same time.",
    ),
}
"""Each check of the audits, as its name and what one of its findings says."""
STATES = {
    CANDIDATE: ("not checked yet", "Only the program has read these."),
    CONFIRMED: ("confirmed", "A reader opened the texts and found what the finding says."),
    WITHDRAWN: ("withdrawn", "A reader opened the texts and found that the program misread them."),
}
STATE_LABELS = {CANDIDATE: "Not checked yet", CONFIRMED: "Confirmed", WITHDRAWN: "Withdrawn"}
TIMINGS = {
    "current": ("in the law of today", "The citing words are in force, and what they cite is not."),
    "past": (
        "in the past only",
        "It was so for a time. The words have since been replaced, or what they cite is back.",
    ),
    "future": ("still to come", "The change is published, and has not taken effect."),
}
RESTS_ON = {
    "parsed-text": "The program read the citation in the words of the law, and it can misread.",
    "publisher-data": "It rests on what the publisher records about the law, not on its words.",
}
ROLES = {
    "citing": "The text that cites",
    "cited": "What it cites",
    "amending": "The text that amends",
    "amended": "What it amends",
    "dated": "The text with the dates",
    "numbered": "A text with the number",
}
INFORMATIVE = (
    "The program read consolidated texts, which the publisher offers for information. "
    "What it found may come from the consolidation, and not from the official gazette."
)
CONFIRMED_MEANS = (
    "Confirmed means that a person or a named model read the texts and found what the finding "
    "says. It does not mean that a law is wrong or invalid."
)


def path_of(place: str) -> str:
    """Return the folder of a place's statute health in the built site."""
    return f"jurisdictions/{place}/{FOLDER}"


def tabs(site: Site, place: str, root: str, *, health_page: bool) -> Markup:
    """Return the two tabs of a place's page, or nothing where it has no audit."""
    if place not in site.audits:
        return Markup("")
    items = (("Topics", f"jurisdictions/{place}/", False), ("Statute health", path_of(place), True))
    return h(
        "nav",
        [
            h("a", words, href=root + target, aria_current="page" if on == health_page else None)
            for words, target, on in items
        ],
        cls="tabs",
        aria_label="Views of this place",
    )


def scale(total: int) -> int:
    """Return how many findings one dot stands for: 1, 10, 100 and so on, for so many at most."""
    per = 1
    while total > MOST_DOTS * per:
        per *= 10
    return per


def key(per: int) -> str:
    """Return the words that say what a dot stands for."""
    if per == 1:
        return "One dot is one finding."
    return f"One dot is {values.number(per)} findings, and the last of a kind may be fewer."


def rows_of(count: int, per: int) -> int:
    """Return how many dots a count takes, the last one for what is left over."""
    return -(-count // per)


def field(by_state: Mapping[str, int], total: int) -> Markup:
    """Return the findings as a field of dots: lit once confirmed, struck once withdrawn.

    The lit dots come first and hold the one gradient. The last of them is as
    large as its share, as on the map, so the first findings confirmed are seen.
    """
    per = scale(total)
    lit, struck = (rows_of(by_state[state], per) for state in (CONFIRMED, WITHDRAWN))
    every = max(rows_of(total, per), lit + struck)
    marks = []
    for index in range(every):
        if index < lit:
            radius = dots.lit_radius(min(per, by_state[CONFIRMED] - index * per), per)
            place = (index + 0.5) / every
            look = dots.lit_style(place, 1 - place, 0.02)
            marks.append(h("i", cls="on", style=f"--rad:{radius};{look}"))
        else:
            marks.append(h("i", cls="struck" if index < lit + struck else None))
    said = ", ".join(f"{values.number(by_state[s])} {words}" for s, (words, _) in STATES.items())
    return h(
        "div", marks, cls="field", role="img", aria_label=f"The findings: {said}", data_field=True
    )


def states(by_state: Mapping[str, int]) -> Markup:
    """Return the counts of findings by state, each with what the state means."""
    return h(
        "dl",
        [
            h(
                "div",
                h("dt", h("i", cls=f"mark mark-{state}", aria_hidden="true"), words),
                h("dd", values.number(by_state[state])),
                h("dd", means, cls="state-means"),
            )
            for state, (words, means) in STATES.items()
        ],
        cls="health-states",
    )


def split(counted: Mapping[str, int], total: int) -> Markup:
    """Return the findings by how they stand on the day of the run, each kind as its dots."""
    per = scale(total)
    return h(
        "ul",
        [
            h(
                "li",
                h("p", values.number(counted[name]), cls="split-number"),
                h("p", h("strong", words), " ", means, cls="split-words"),
                h(
                    "div",
                    [h("i")] * rows_of(counted[name], per),
                    cls=f"split-dots split-{name}",
                    aria_hidden="true",
                    data_field=True,
                ),
            )
            for name, (words, means) in TIMINGS.items()
        ],
        cls="split",
    )


def host(address: str) -> str:
    """Return the name of the site an address is on."""
    return urllib.parse.urlsplit(address).hostname or address


def named(text: Mapping[str, Any]) -> Markup:
    """Return a text's name as the publisher and the text mirror give it: the law, then the part."""
    part = str(text["provision"] or "").partition("/")[2] or text["provision"]
    return h("span", str(text["norm"]), f", {part}" if part else None, cls="text-name")


def text_line(text: Mapping[str, Any]) -> Markup:
    """Return one text of a finding: its part in it, its name, its day and its official page."""
    day = f"wording of {values.date(text['version'])}" if text["version"] else None
    return h(
        "li",
        h("span", ROLES[text["role"]], cls="label"),
        named(text),
        h("span", day, cls="text-day") if day else None,
        web_link(f"Read it at {host(text['official_url'])}", text["official_url"], cls="more"),
    )


def verdict(finding: Mapping[str, Any]) -> Markup | None:
    """Return who checked a finding, with which model, when, and what they wrote."""
    review = finding["review"]
    if review is None:
        return None
    by = f"with the model {review['model']}" if review["model"] else "without a model"
    return h(
        "p",
        h("strong", f"{STATE_LABELS[finding['state']]}."),
        f" Checked by {review['account']}, {by}, on {values.date(review['at'][:10])}. ",
        h("q", str(review["note"])),
        cls="verdict",
    )


def entry(finding: Mapping[str, Any], *, opened: bool = False) -> Markup:
    """Return one finding, folded to a line: opened, its statement and its official texts."""
    first, *others = finding["texts"]
    joined = " cites " if finding["check"].startswith("reference-") else " and "
    return h(
        "li",
        h(
            "details",
            h(
                "summary",
                h("i", cls=f"mark mark-{finding['state']}", aria_hidden="true"),
                h("span", named(first), [[joined, named(text)] for text in others]),
                h("span", STATE_LABELS[finding["state"]], cls="finding-state"),
            ),
            h(
                "div",
                verdict(finding),
                h("p", str(finding["statement"]), cls="statement"),
                h("ul", [text_line(text) for text in finding["texts"]], cls="finding-texts"),
                h(
                    "p",
                    RESTS_ON[finding["rests_on"]],
                    " ",
                    INFORMATIVE if not all(t["authentic"] for t in finding["texts"]) else None,
                    cls="caption",
                ),
                h("p", str(finding["id"]), cls="finding-id"),
                cls="finding-body",
            ),
            open=opened,
        ),
        cls="finding",
    )


def sample(audit: Audit) -> list[health.Json]:
    """Return the first findings of the file that no one has checked and that hold today.

    The file is in the order of the ids, which are hashes, so the first are no
    one's choice. Where no finding says how it stands today, any unchecked one will do.
    """
    waiting = [finding for finding in audit.findings if finding["state"] == CANDIDATE]
    today = [finding for finding in waiting if finding["on_run_date"] == "current"]
    return (today or waiting)[:SAMPLE]


def checked(audit: Audit) -> list[health.Json]:
    """Return every finding that someone has checked, the newest reading first."""
    read = [finding for finding in audit.findings if finding["review"] is not None]
    return sorted(read, key=lambda f: (f["review"]["at"], f["id"]), reverse=True)


def to_read(audit: Audit, state: str) -> Markup:
    """Return the section with a few unchecked findings and how to check them, while any is left."""
    shown = sample(audit)
    if not shown:
        return Markup("")
    return h(
        "section",
        h("h2", "Open one and read it.", id="read-title", cls="headline"),
        h(
            "p",
            "These are the first in the file that no one has checked. The file is in an order that "
            "says nothing about them, so they were not picked. Open both texts, and see whether "
            "the first does cite the second.",
            cls="lede",
        ),
        h("ul", [entry(f, opened=not i) for i, f in enumerate(shown)], cls="findings"),
        checking.invitation(audit, state),
        aria_labelledby="read-title",
    )


def readings(audit: Audit, root: str) -> Markup:
    """Return the section with the findings someone has checked, newest first."""
    listed = checked(audit)
    title = h("h2", "Checked, and by whom.", id="checked-title", cls="headline")
    if not listed:
        words = "No one has checked a finding yet. Each one that is checked will be listed here, "
        inside: list[object] = [h("p", words, "with who read the texts.", cls="lede")]
    else:
        inside = [
            h("p", CONFIRMED_MEANS, cls="lede"),
            h("ul", [entry(finding) for finding in listed[:NEWEST]], cls="findings"),
        ]
        if len(listed) > NEWEST:
            target = f"{root}{path_of(audit.tag.place)}{CHECKED}"
            inside.append(
                h(
                    "p",
                    h("a", "Every checked finding", cls="more", href=target),
                    cls="findings-more",
                )
            )
    return h("section", title, inside, aria_labelledby="checked-title")


def held_back(by_check: Sequence[Mapping[str, Any]]) -> Markup:
    """Return the section on the checks that ran and whose findings are not published."""
    held = [item for item in by_check if item["held_back"] is not None]
    if not held:
        return Markup("")
    items = []
    for item in held:
        name, says = CHECKS[item["check"]]
        back = item["held_back"]
        items.append(
            h(
                "li",
                h("h3", name),
                h("p", values.number(back[CANDIDATE]), cls="held-number"),
                h("p", "unchecked and not published", cls="caption"),
                h("p", says),
                h("p", h("strong", "Why it is held back. "), str(back["reason"])),
            )
        )
    return h(
        "section",
        h("h2", "What is held back.", id="held-title", cls="headline"),
        h(
            "p",
            "The program looked for these too, and it found some. They are not published, because "
            "a sample read by hand has not shown that this kind of finding can be relied on.",
            cls="lede",
        ),
        h("ul", items, cls="held"),
        aria_labelledby="held-title",
    )


def commit(repo: str, name: str) -> Markup:
    """Return a commit of a repository on GitHub, as a link."""
    return h("a", name[:12], href=f"https://github.com/{repo}/commit/{name}", cls="mono")


def the_run(site: Site, audit: Audit) -> Markup:
    """Return the note at the foot: the run, its files to download, the licence and the credit."""
    run, collection = audit.summary["run"], audit.summary["collection"]
    credit = site.export.board["licence"]["attribution"]
    facts = [
        ("Day of the run", values.date(run["date"])),
        ("Program", [f"{audit.repo} at ", commit(audit.repo, run["audit_commit"])]),
        ("Parser", f"{run['parser']['name']} {run['parser']['version']}"),
        ("Texts read", [run["texts"]["repo"], " at ", commit(*(run["texts"][k] for k in PIN))]),
    ]
    files = (health.SUMMARY, health.FINDINGS, str(audit.summary["measures"]["file"]))
    return h(
        "aside",
        h("h2", "The run, and its files", cls="label"),
        h("dl", [h("div", h("dt", k), h("dd", v)) for k, v in facts], cls="facts"),
        h("p", str(collection["description"])),
        h(
            "ul",
            h("li", h("a", f"The release {audit.tag.name}", href=audit.release)),
            [h("li", h("a", name, href=audit.file(name))) for name in files],
            cls="data-files",
        ),
        h(
            "p",
            "Licence: ",
            h("a", "CC BY 4.0", href="https://creativecommons.org/licenses/by/4.0/"),
            ". To cite: ",
            h("span", f"{credit}. Audit {audit.tag.name} of {audit.repo}.", cls="cite-as"),
        ),
        cls="data-note",
    )


def published(by_check: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Return the checks whose findings are in the audit's file."""
    return [item for item in by_check if item["held_back"] is None]


def what_it_says(audit: Audit) -> Markup:
    """Return what a finding of each published check says, and how its findings stand today."""
    found = audit.summary["findings"]
    several = len(published(found["by_check"])) > 1
    blocks = []
    for item in published(found["by_check"]):
        name, says = CHECKS[item["check"]]
        dated = item["on_run_date"]
        blocks.append(
            h(
                "div",
                h("h3", name) if several else None,
                h("p", says, cls="lede"),
                states(item) if several else None,
                split(dated, found["total"]) if dated is not None else None,
            )
        )
    return Markup("".join(blocks))


def page(site: Site, audit: Audit, dot: Markup, title: Markup, ids: str) -> Page:
    """Return the statute health page of one place, under the heading its own page has."""
    place = audit.tag.place
    name = str(site.export.jurisdiction(place)["name"])
    path = path_of(place) + "index.html"
    root = root_of(path)
    summary = audit.summary
    collection, found = summary["collection"], summary["findings"]
    content = fill(
        site.template("statutes"),
        {
            "root": root,
            "dot": dot,
            "name": title,
            "ids": ids,
            "tabs": tabs(site, place, root, health_page=True),
            "date": values.date(summary["run"]["date"]),
            "read": values.number(collection["norms_parsed"]),
            "norms": values.number(collection["norms"]),
            "provisions": values.number(collection["provisions_parsed"]),
            "total": values.number(found["total"]),
            "notice": summary["notice"],
            "field": field(found["by_state"], found["total"]),
            "key": key(scale(found["total"])),
            "states": states(found["by_state"]),
            "says": what_it_says(audit),
            "to_read": to_read(audit, site.checking),
            "readings": readings(audit, root),
            "held_back": held_back(found["by_check"]),
            "run": the_run(site, audit),
        },
    )
    return Page(
        path=path,
        title=f"Statute health of {name} · Open World Laws",
        description=(
            f"A program read {values.number(collection['norms_parsed'])} laws of {name} and "
            f"published {values.number(found['total'])} findings to check against the texts."
        ),
        content=content,
        scripts=("statutes.js",),
        body_class="health-page",
    )


def checked_pages(site: Site, audit: Audit) -> Iterator[Page]:
    """Yield the pages that list every checked finding, where the tab does not hold them all."""
    listed = checked(audit)
    if len(listed) <= NEWEST:
        return
    place = audit.tag.place
    name = str(site.export.jurisdiction(place)["name"])
    batches = list(itertools.batched(listed, ON_A_PAGE))
    for number, batch in enumerate(batches, 1):
        folder = f"{path_of(place)}{CHECKED}"
        path = f"{folder}{f'{number}/' if number > 1 else ''}index.html"
        root = root_of(path)
        turns = [
            h(
                "a",
                str(n),
                href=f"{root}{folder}{f'{n}/' if n > 1 else ''}",
                aria_current="page" if n == number else None,
            )
            for n in range(1, len(batches) + 1)
        ]
        content = h(
            "article",
            h(
                "header",
                h("a", f"Statute health of {name}", cls="back", href=root + path_of(place)),
                h("h1", "Every checked finding", cls="display"),
                h("p", CONFIRMED_MEANS, cls="lede"),
            ),
            h("section", h("ul", [entry(finding) for finding in batch], cls="findings")),
            h("nav", turns, cls="turns", aria_label="Pages") if len(batches) > 1 else None,
            cls="health",
        )
        yield Page(
            path=path,
            title=f"Checked findings of {name}, page {number} · Open World Laws",
            description=f"The findings of the audit of {name} that someone has checked.",
            content=content,
            body_class="health-page",
        )
