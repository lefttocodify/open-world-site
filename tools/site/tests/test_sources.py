"""Tests of how a cell's page shows a source: with a title or without, and as first published."""

from __future__ import annotations

import copy
import dataclasses
import re
import unittest
from typing import Any

import support
from sitelib import audit, jsonschema, shell
from sitelib.pages import cell as cells

EXAMPLE = "ZZ:labor.minimum-wage"


def untitled() -> tuple[dict[str, Any], str]:
    """Return the worked example with its first source given no title, and that source's id."""
    cell = copy.deepcopy(support.site(made_up=False).export.cells[EXAMPLE])
    cell["sources"][0]["title"] = None
    return cell, str(cell["sources"][0]["provision"])


def first_published() -> dict[str, Any]:
    """Return the worked example with its first source held as its gazette first published it."""
    cell = copy.deepcopy(support.site(made_up=False).export.cells[EXAMPLE])
    cell["sources"][0]["first_published"] = True
    return cell


def first_source(page: str) -> str:
    start = page.index('<li class="source"')
    return page[start : page.index("</li>", start)]


class Untitled(unittest.TestCase):
    def test_the_contract_takes_a_source_without_a_title(self) -> None:
        cell, _ = untitled()
        validator = jsonschema.Validator(support.read(support.SCHEMAS / "cell.schema.json"))
        self.assertEqual(validator.errors(cell), [])
        cell["sources"][0]["title"] = ""
        self.assertNotEqual(validator.errors(cell), [])

    def test_it_is_headed_by_its_provision_and_never_by_a_word_for_nothing(self) -> None:
        cell, provision = untitled()
        shown = first_source(str(cells.sources(cell)))
        self.assertIn(f'<h3><span class="provision">{provision}</span></h3>', shown)
        self.assertEqual(shown.count('class="provision"'), 1)
        for nothing in ("None", "null", "<h3></h3>", 'href=""', "<a></a>"):
            self.assertNotIn(nothing, shown)
        self.assertNotRegex(shown, r"<a\b[^>]*>\s*</a>")
        self.assertIn("In force from", shown)

    def test_a_titled_source_keeps_its_title_and_its_provision_under_it(self) -> None:
        cell = support.site(made_up=False).export.cells[EXAMPLE]
        shown = first_source(str(cells.sources(cell)))
        title = str(cell["sources"][0]["title"])
        self.assertIn(f"<h3>{title}</h3>", shown)
        self.assertIn(f'<span class="provision">{cell["sources"][0]["provision"]}</span> · ', shown)

    def test_the_whole_page_of_such_a_cell_is_sound(self) -> None:
        site = support.site(made_up=False)
        cell, _ = untitled()
        given = dataclasses.replace(
            site,
            export=dataclasses.replace(site.export, cells={**site.export.cells, EXAMPLE: cell}),
        )
        page = shell.render(given, cells.page(given, cell))
        self.assertNotRegex(page, r">\s*(?:None|null)\s*<")
        written = support.scratch() / "untitled-source.html"
        written.write_text(page, encoding="utf-8")
        self.assertEqual(audit.read(written).problems, [])
        self.assertTrue(re.search(r"<h3><span class=\"provision\">", page))


class FirstPublished(unittest.TestCase):
    LABEL = "As first published; the publisher’s record lists no later change naming the provision."  # noqa: RUF001

    def test_the_contract_takes_the_key_only_as_true(self) -> None:
        cell = first_published()
        validator = jsonschema.Validator(support.read(support.SCHEMAS / "cell.schema.json"))
        self.assertEqual(validator.errors(cell), [])
        cell["sources"][0]["first_published"] = False
        self.assertNotEqual(validator.errors(cell), [])

    def test_such_a_source_carries_the_label_and_no_other_does(self) -> None:
        self.assertEqual(self.LABEL, cells.FIRST_PUBLISHED)
        shown = str(cells.sources(first_published()))
        self.assertEqual(shown.count(self.LABEL), 1)
        self.assertIn(self.LABEL, first_source(shown))
        plain = support.site(made_up=False).export.cells[EXAMPLE]
        self.assertNotIn("first published", str(cells.sources(plain)).lower())

    def test_the_fixture_holds_no_such_source_and_no_page_says_so(self) -> None:
        """The mirror the fixture was read from marks none, so the label is tested above."""
        held = [
            source
            for cell in support.site(made_up=False).export.cells.values()
            for source in cell["sources"]
            if "first_published" in source
        ]
        self.assertEqual(held, [])
        for page in sorted((support.real_site() / "cells").rglob("*.html")):
            self.assertNotIn(self.LABEL, page.read_text(encoding="utf-8"), page)


if __name__ == "__main__":
    unittest.main()
