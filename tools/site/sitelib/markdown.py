"""Render the small part of Markdown that a cell's notes use, with everything escaped.

Headings, paragraphs, lists of one level, fenced code, and inside a line: code,
strong, emphasis and links to http or https. Anything else is shown as its text.
The notes are an author's words, so no HTML in them is ever passed through.
"""

from __future__ import annotations

import re

from sitelib.markup import Markup, escape, h

INLINE = re.compile(
    r"`(?P<code>[^`]+)`"
    r"|\*\*(?P<strong>[^*]+)\*\*"
    r"|\*(?P<em>[^*]+)\*"
    r"|\[(?P<text>[^\]]+)\]\((?P<link>https?://[^)\s]+)\)"
)
HEADING = re.compile(r"(#{1,6})\s+(.*)")
BULLET = re.compile(r"[-*]\s+(.*)")
NUMBERED = re.compile(r"[0-9]+[.)]\s+(.*)")
FENCE = "```"
DEEPEST_HEADING = 6


def inline(text: str) -> Markup:
    """Render the marks inside one line."""
    parts: list[str] = []
    last = 0
    for match in INLINE.finditer(text):
        parts.append(escape(text[last : match.start()]))
        if match["code"] is not None:
            parts.append(h("code", match["code"]))
        elif match["strong"] is not None:
            parts.append(h("strong", match["strong"]))
        elif match["em"] is not None:
            parts.append(h("em", match["em"]))
        else:
            parts.append(h("a", match["text"], href=match["link"], rel="nofollow noopener"))
        last = match.end()
    parts.append(escape(text[last:]))
    return Markup("".join(parts))


class _Blocks:
    """The blocks read so far, and the paragraph or list that is still open."""

    def __init__(self, base: int) -> None:
        self.base = base
        self.out: list[Markup] = []
        self.paragraph: list[str] = []
        self.items: list[Markup] = []
        self.list_tag = "ul"

    def close(self) -> None:
        if self.paragraph:
            self.out.append(h("p", inline(" ".join(self.paragraph))))
            self.paragraph = []
        if self.items:
            self.out.append(h(self.list_tag, self.items))
            self.items = []

    def item(self, tag: str, text: str) -> None:
        if self.paragraph or (self.items and self.list_tag != tag):
            self.close()
        self.list_tag = tag
        self.items.append(h("li", inline(text)))

    def line(self, line: str) -> None:
        stripped = line.strip()
        heading = HEADING.fullmatch(stripped)
        bullet = BULLET.fullmatch(stripped)
        numbered = NUMBERED.fullmatch(stripped)
        if not stripped:
            self.close()
        elif heading:
            self.close()
            level = min(DEEPEST_HEADING, len(heading[1]) + self.base - 1)
            self.out.append(h(f"h{level}", inline(heading[2])))
        elif bullet:
            self.item("ul", bullet[1])
        elif numbered:
            self.item("ol", numbered[1])
        elif self.items and line.startswith((" ", "\t")):
            self.items[-1] = Markup(
                self.items[-1][: -len("</li>")] + " " + inline(stripped) + "</li>"
            )
        else:
            if self.items:
                self.close()
            self.paragraph.append(stripped)


def render(text: str, base: int = 3) -> Markup:
    """Render notes as HTML. A `#` heading becomes a heading of level `base`."""
    blocks = _Blocks(base)
    code: list[str] | None = None
    for line in text.splitlines():
        if line.strip().startswith(FENCE):
            if code is None:
                blocks.close()
                code = []
            else:
                blocks.out.append(h("pre", h("code", "\n".join(code))))
                code = None
        elif code is not None:
            code.append(line)
        else:
            blocks.line(line)
    if code is not None:
        blocks.out.append(h("pre", h("code", "\n".join(code))))
    blocks.close()
    return Markup("".join(blocks.out))
