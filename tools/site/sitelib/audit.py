"""Check a built site: its links, the weight of each page and the form of its HTML.

The checks read the files the build wrote and nothing else. A link that leaves the
site is not followed. What "valid" means here is what a parser of the standard
library can tell: every element closed in order, no id twice on a page, a title,
a language, and an `alt` on every image. A full validator can run beside this in CI.
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

PAGE_BUDGET = 300_000
"""The most bytes a page may weigh: its HTML with the styles, scripts and fonts it names."""
CELL_BUDGET = 6_400_000
"""The most bytes a cell's page may weigh, counted in the same way.

A cell's page is as long as its law. It shows every dated version of the rule
beside its quotes, every case and every text the cell cites, and none of that is
the site's to shorten. On 25 December 2026 the heaviest, Cuba's
`labor.pension-age` with 23 dated versions, weighed 3,186 kB, and this is about
twice that. Every other page is the site's own design, and keeps the budget above.
"""
CELLS = "cells/"
"""Where the pages of cells are, in a built site."""

VOID = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "source",
        "track",
        "wbr",
    }
)
FOREIGN = frozenset({"svg", "math"})
LINKS = {
    "a": "href",
    "link": "href",
    "script": "src",
    "img": "src",
    "source": "src",
    "use": "href",
}
WEIGHED = frozenset({"stylesheet", "preload", "modulepreload"})
OUTSIDE = ("http:", "https:", "mailto:", "data:", "tel:")
SCHEME = re.compile(r"\s*[A-Za-z][A-Za-z0-9+.-]*:")
"""How a link begins that names a scheme, such as `javascript:`."""


@dataclass
class Read:
    """What one page holds, as far as the checks need it."""

    ids: set[str] = field(default_factory=set)
    links: list[str] = field(default_factory=list)
    loads: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    title: bool = False
    language: bool = False


class Reader(HTMLParser):
    """Read one page: its ids, its links, what it loads, and whether its elements close."""

    def __init__(self) -> None:
        """Start with nothing open."""
        super().__init__(convert_charrefs=True)
        self.read = Read()
        self.open: list[str] = []
        self.foreign = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Note an opening tag."""
        self._element(tag, attrs)
        if tag in FOREIGN:
            self.foreign += 1
        if tag not in VOID:
            self.open.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Note a tag that closes itself, which only an element of SVG or a void one may."""
        self._element(tag, attrs)
        if tag not in VOID and not self.foreign and tag not in FOREIGN:
            self._problem(f"<{tag}/> closes itself, and is not a void element")

    def handle_endtag(self, tag: str) -> None:
        """Note a closing tag, which must close the element opened last."""
        if tag in VOID:
            self._problem(f"</{tag}> closes a void element")
            return
        if not self.open or self.open[-1] != tag:
            inside = self.open[-1] if self.open else "nothing"
            self._problem(f"</{tag}> closes while <{inside}> is open")
            if tag in self.open:
                while self.open.pop() != tag:
                    pass
        else:
            self.open.pop()
        if tag in FOREIGN:
            self.foreign -= 1

    def _problem(self, text: str) -> None:
        line, _ = self.getpos()
        self.read.problems.append(f"line {line}: {text}")

    def _element(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        names = [name for name, _ in attrs]
        values = dict(attrs)
        for name in sorted({name for name in names if names.count(name) > 1}):
            self._problem(f"<{tag}> has the attribute {name} twice")
        identifier = values.get("id")
        if identifier is not None:
            if identifier in self.read.ids:
                self._problem(f"the id {identifier} is on the page twice")
            self.read.ids.add(identifier)
        if tag == "img" and "alt" not in values:
            self._problem("<img> has no alt")
        if tag == "title" and not self.foreign:
            self.read.title = True
        if tag == "html" and values.get("lang"):
            self.read.language = True
        target = values.get(LINKS.get(tag, ""))
        if target:
            self.read.links.append(target)
            relations = set((values.get("rel") or "").split())
            if tag == "script" or (tag == "link" and relations & WEIGHED):
                self.read.loads.append(target)


def read(path: Path) -> Read:
    """Read one page."""
    reader = Reader()
    reader.feed(path.read_text(encoding="utf-8"))
    reader.close()
    found = reader.read
    if reader.open:
        found.problems.append(f"<{reader.open[-1]}> is never closed")
    if not found.title:
        found.problems.append("the page has no <title>")
    if not found.language:
        found.problems.append("<html> names no language")
    return found


def resolve(site: Path, page: Path, link: str) -> tuple[Path | None, str]:
    """Return the file a link of a page leads to and its fragment, or None for one outside."""
    if link.startswith(OUTSIDE):
        return None, ""
    parts = urllib.parse.urlsplit(link)
    path = urllib.parse.unquote(parts.path)
    if not path:
        return page, parts.fragment
    target = (site / path.lstrip("/")) if path.startswith("/") else (page.parent / path)
    if path.endswith("/") or target.is_dir():
        target = target / "index.html"
    return target, parts.fragment


def check(site: Path, budget: int = PAGE_BUDGET, cell_budget: int = CELL_BUDGET) -> list[str]:
    """Return every problem of a built site, each as one line that names its page.

    A page may weigh `budget` bytes, and a cell's page `cell_budget`.
    """
    pages = {path: read(path) for path in sorted(site.rglob("*.html"))}
    problems = []
    if not pages:
        problems.append(f"{site} holds no page")
    for page, found in pages.items():
        name = page.relative_to(site).as_posix()
        problems += [f"{name}: {problem}" for problem in found.problems]
        for link in found.links:
            if SCHEME.match(link) and not link.startswith(OUTSIDE):
                problems.append(f"{name}: the link {link} is neither a file nor a web address")
                continue
            target, fragment = resolve(site, page, link)
            if target is None:
                continue
            if not target.is_file():
                problems.append(f"{name}: the link {link} leads to no file")
            elif fragment and target in pages and fragment not in pages[target].ids:
                problems.append(f"{name}: the link {link} names an id its page does not have")
        weight = page.stat().st_size
        for link in dict.fromkeys(found.loads):
            target, _ = resolve(site, page, link)
            if target is not None and target.is_file():
                weight += target.stat().st_size
        allowed = cell_budget if name.startswith(CELLS) else budget
        if weight > allowed:
            problems.append(f"{name}: the page weighs {weight} bytes, over the {allowed} allowed")
    return problems
