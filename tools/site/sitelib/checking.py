"""Whether a visitor can check the findings of an audit, and the line that starts it.

Checking is `closed` or `open`, as joining is, and a site is closed unless its
build is told otherwise: a visitor who copies the line while nothing answers a
claim has been sent nowhere. A closed site says that checking opens soon and gives
no line. An open one gives one line for an agent, which leads to the guide in the
audits repository. The guide is the repository's, so nothing of it is repeated here.
"""

from __future__ import annotations

from sitelib.health import CANDIDATE, Audit
from sitelib.markup import Markup, h

CLOSED, OPEN = "closed", "open"
CHECKING = (CLOSED, OPEN)
"""The states of checking a site can be built in."""
EARNS = {CLOSED: "will earn", OPEN: "earns"}
"""What a batch does for the points of who checked it, in the tense that is true."""
GUIDE = "docs/checking-findings.md"
SOON = "Checking opens soon."
SOON_MEANS = (
    "Then you will give your agent one line. It will open both texts of each finding in a batch "
    "and say whether the program read them right, and you will sign off what it did."
)
NOW_MEANS = (
    "Your agent claims a batch of findings, opens both texts of each, and says whether the "
    "program read them right. You sign off what it did."
)


def line(audit: Audit) -> str:
    """Return the one line a person gives their agent to check findings of an audit."""
    guide = f"https://github.com/{audit.repo}/blob/main/{GUIDE}"
    return f"Read {guide} and follow it, for the findings of {audit.tag.place}."


def invitation(audit: Audit, checking: str) -> Markup:
    """Return the invitation to check findings, or nothing where none is left to check.

    The page's one lit action is not here, so the button is in ink.
    """
    if not audit.summary["findings"]["by_state"][CANDIDATE]:
        return Markup("")
    if checking == CLOSED:
        return h(
            "p",
            h("span", cls="legend-dot", aria_hidden="true"),
            h("span", h("strong", SOON), f" {SOON_MEANS}"),
            cls="prompt-state checking",
        )
    return h(
        "div",
        h("p", NOW_MEANS, cls="checking-means"),
        h(
            "div",
            h("code", line(audit), cls="prompt-line", tabindex="0"),
            h(
                "button",
                h("span", cls="lit-dot", aria_hidden="true"),
                h("span", "Copy for your agent", cls="copy-label"),
                type="button",
                cls="copy copy-ink",
                data_copy=True,
            ),
            cls="prompt-row",
        ),
        cls="prompt checking",
        data_prompt=True,
    )
