"""Write and read `_headers`, the file that tells Cloudflare Pages what to send with each answer.

The build writes one at the root of the site, with two kinds of rule:

- Every answer carries a content security policy that allows only the site
  itself: its own scripts, styles, images, fonts and data, and nothing from any
  other address. A page loads nothing from elsewhere, so the policy changes
  nothing a visitor sees. It is there so that it stays so.
- The files under `assets/` and `fonts/` may be kept by a browser for a year.
  Each of those folders holds one folder named by a hash of its content, so a
  file there never changes.

The pages draw each dot with a size and a colour given in its `style`
attribute, so the policy allows `style` attributes. It allows no style element
and no script in a page, and no style sheet or script from another address.

Pages reads the file in a form of its own: a path on one line, then a header on
each indented line under it. A `*` in a path stands for anything.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

NAME = "_headers"
POLICY_HEADER = "Content-Security-Policy"
POLICY = (
    ("default-src", "'none'"),
    ("script-src", "'self'"),
    ("style-src", "'self'"),
    ("style-src-attr", "'unsafe-inline'"),
    ("img-src", "'self'"),
    ("font-src", "'self'"),
    ("connect-src", "'self'"),
    ("manifest-src", "'self'"),
    ("base-uri", "'none'"),
    ("form-action", "'none'"),
    ("frame-ancestors", "'none'"),
)
"""The policy, one directive at a time. `'self'` is the site, and `'none'` is nothing."""
KEPT = "public, max-age=31536000, immutable"
"""How long a browser may keep a file that never changes: a year, without asking again."""
EVERYWHERE = "/*"
VERSIONED = ("/assets/*", "/fonts/*")
"""The folders whose files never change, since a hash of their content names them."""
MOST_RULES = 100
MOST_LINE = 2000
"""The most rules, and the longest line, that Cloudflare Pages takes in the file."""


class HeadersError(Exception):
    """The file is not in the form Pages reads, or is over what Pages takes."""


@dataclass(frozen=True)
class Rule:
    """The headers that go with every path a pattern matches."""

    path: str
    headers: tuple[tuple[str, str], ...]

    def matches(self, path: str) -> bool:
        """Say whether the rule is for a path, where a `*` in the pattern is anything."""
        before, star, after = self.path.partition("*")
        if not star:
            return path == self.path
        return (
            len(path) >= len(before) + len(after)
            and path.startswith(before)
            and path.endswith(after)
        )


def policy() -> str:
    """Return the content security policy, as the value of its header."""
    return "; ".join(f"{directive} {source}" for directive, source in POLICY)


def text() -> str:
    """Return the file the build writes."""
    lines = [
        EVERYWHERE,
        f"  {POLICY_HEADER}: {policy()}",
        "  X-Content-Type-Options: nosniff",
    ]
    for path in VERSIONED:
        lines += [path, f"  Cache-Control: {KEPT}"]
    return "\n".join(lines) + "\n"


def read(written: str) -> list[Rule]:
    """Read the file into its rules.

    Raises:
        HeadersError: a header stands under no path, a line is not a path or a
            header, or the file is over what Pages takes.
    """
    rules: list[tuple[str, list[tuple[str, str]]]] = []
    for number, line in enumerate(written.splitlines(), 1):
        if len(line) > MOST_LINE:
            raise HeadersError(f"line {number} of {NAME} is over {MOST_LINE} characters")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            rules.append((line.strip(), []))
            continue
        name, colon, value = line.strip().partition(":")
        if not rules or not colon or not name.strip() or not value.strip():
            raise HeadersError(f"line {number} of {NAME} is neither a path nor a header")
        rules[-1][1].append((name.strip(), value.strip()))
    if len(rules) > MOST_RULES:
        raise HeadersError(f"{NAME} holds {len(rules)} rules, and Pages takes {MOST_RULES}")
    return [Rule(path, tuple(headers)) for path, headers in rules]


def sent_with(rules: Sequence[Rule], path: str, name: str) -> str | None:
    """Return the value of a header that the rules give a path, or None.

    Pages joins the values of a header that more than one rule gives.
    """
    values = [
        value
        for rule in rules
        if rule.matches(path)
        for header, value in rule.headers
        if header.lower() == name.lower()
    ]
    return ", ".join(values) if values else None
