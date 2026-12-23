"""Tests of how a cell's page shows a source: with a title or without, and from a first publication.

A source may also name the account that asked the text mirror for its text. No page
shows that account yet, and the tests hold that such a source breaks nothing.
"""

from __future__ import annotations

import copy
import dataclasses
import re
import unittest
from typing import Any

import support
from sitelib import audit, jsonschema, shell, values
from sitelib.pages import cell as cells

EXAMPLE = "ZZ:labor.minimum-wage"
REQUESTER = {"account_id": 9000000001, "login": "an-account-that-asked"}
"""A made-up account, in the shape the contract gives the account that asked for a text."""


def untitled() -> tuple[dict[str, Any], str]:
    """Return the worked example with its first source given no title, and that source's id."""
    cell = copy.deepcopy(support.site(made_up=False).export.cells[EXAMPLE])
    cell["sources"][0]["title"] = None
    return cell, str(cell["sources"][0]["provision"])


def first_published() -> dict[str, Any]:
    """Return the worked example with its first source from its gazette's first publication."""
    cell = copy.deepcopy(support.site(made_up=False).export.cells[EXAMPLE])
    cell["sources"][0]["first_published"] = True
    return cell


def requested() -> dict[str, Any]:
    """Return the worked example with its first source naming the account that asked for it."""
    cell = copy.deepcopy(support.site(made_up=False).export.cells[EXAMPLE])
    cell["sources"][0]["requested_by"] = dict(REQUESTER)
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
    LABEL = (
        "From the gazette’s first publication, with any correction of errors; "  # noqa: RUF001
        "the publisher’s record lists no later change naming the provision."  # noqa: RUF001
    )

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
        self.assertNotIn("first publication", str(cells.sources(plain)).lower())

    def test_such_a_source_is_not_said_to_be_in_force_from_its_day(self) -> None:
        plain = first_source(str(cells.sources(support.site(made_up=False).export.cells[EXAMPLE])))
        shown = first_source(str(cells.sources(first_published())))
        day = values.date(first_published()["sources"][0]["version"])
        self.assertIn(f"In force from {day}", plain)
        self.assertNotIn("In force from", shown)
        self.assertIn(f"Version of {day}", shown)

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


class RequestedBy(unittest.TestCase):
    def test_the_contract_takes_the_key_as_an_account_and_as_nothing_else(self) -> None:
        cell = requested()
        validator = jsonschema.Validator(support.read(support.SCHEMAS / "cell.schema.json"))
        self.assertEqual(validator.errors(cell), [])
        cell["sources"][0]["requested_by"]["login"] = None
        self.assertEqual(validator.errors(cell), [])
        for other in (None, REQUESTER["login"], {"login": REQUESTER["login"]}, {}):
            cell["sources"][0]["requested_by"] = other
            with self.subTest(other=other):
                self.assertNotEqual(validator.errors(cell), [])

    def test_the_made_up_export_names_an_account_for_some_sources_and_for_not_all(self) -> None:
        cells = [support.read(path) for path in support.data_files(support.demo_export() / "cells")]
        sources = [source for cell in cells for source in cell["sources"]]
        asked = [source["requested_by"] for source in sources if "requested_by" in source]
        self.assertTrue(asked)
        self.assertLess(len(asked), len(sources))
        for account in asked:
            self.assertTrue(str(account["login"]).startswith("made-up-"), account)

    def test_the_made_up_ledger_records_the_same_account_for_the_snapshot(self) -> None:
        def snapshot(entry: dict[str, Any]) -> tuple[str, ...]:
            return tuple(
                str(entry[key]) for key in ("jurisdiction", "provision", "version", "language")
            )

        for path in support.data_files(support.demo_export() / "cells"):
            cell = support.read(path)
            said = {snapshot(source): source.get("requested_by") for source in cell["sources"]}
            for revision in cell["revisions"]:
                kept = {snapshot(cited): cited["requested_by"] for cited in revision["sources"]}
                self.assertEqual(kept, said, cell["cell"])

    def test_the_page_of_such_a_cell_is_sound_and_is_the_page_without_the_key(self) -> None:
        """Whether a page names the account is not decided, so the page is what it was."""
        site = support.site(made_up=False)
        cell = requested()
        given = dataclasses.replace(
            site,
            export=dataclasses.replace(site.export, cells={**site.export.cells, EXAMPLE: cell}),
        )
        page = shell.render(given, cells.page(given, cell))
        written = support.scratch() / "requested-source.html"
        written.write_text(page, encoding="utf-8")
        self.assertEqual(audit.read(written).problems, [])
        self.assertNotIn(str(REQUESTER["login"]), page)
        self.assertEqual(page, shell.render(site, cells.page(site, site.export.cells[EXAMPLE])))

    def test_the_site_built_from_the_made_up_export_has_the_page_of_each_such_cell(self) -> None:
        built = support.demo_site()
        found = 0
        for path in support.data_files(support.demo_export() / "cells"):
            cell = support.read(path)
            if any("requested_by" in source for source in cell["sources"]):
                jurisdiction, _, topic = cell["cell"].partition(":")
                page = built / "cells" / jurisdiction / topic / "index.html"
                self.assertTrue(page.is_file(), cell["cell"])
                found += 1
        self.assertGreater(found, 0)

    def test_the_fixture_holds_no_such_source(self) -> None:
        """The real export in the fixture was written before the key, so it is given above."""
        held = [
            source
            for cell in support.site(made_up=False).export.cells.values()
            for source in cell["sources"]
            if "requested_by" in source
        ]
        self.assertEqual(held, [])


if __name__ == "__main__":
    unittest.main()
