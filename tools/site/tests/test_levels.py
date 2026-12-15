"""Tests of what the site says of the levels: a cell is done at L2, and L3 is an extra.

Two independent readings make a cell done. An expert's review is optional and
nothing waits for it, so no page shows its mark as a step, and no sentence
makes it one. What is done is the export's own `done`, which no page works out.
"""

# The pages' words use the typographic apostrophe, which this rule takes for a slip.
# ruff: noqa: RUF001

from __future__ import annotations

import re
import unittest
from pathlib import Path
from typing import Any

import support
from sitelib import dots, join
from sitelib.pages import cell as cells

STEP_MARKS = re.compile(r'<span class="(?:step-dots|walk-dot)"[^>]*>(.*?)</span>', re.DOTALL)
"""The marks beside a step of the home page or of Join, and the mark of a step of About."""
EXPERT_MARK = "glyph-L3"
REQUIRED = ("and then a named expert", "read again and reviewed")
"""Words that made an expert's review the step after the second reading."""


def built_sites() -> list[Path]:
    """Return the built sites: from made-up data, and from real data in each state of joining."""
    states = (join.CLOSED, join.INVITED, join.OPEN)
    return [support.demo_site(), *(support.real_site_with(state) for state in states)]


def trust_block(cell: dict[str, Any]) -> str:
    """Return the part of a made-up cell's page that says how far it has been read."""
    place, topic = str(cell["cell"]).split(":")
    page = support.page(support.demo_site(), f"cells/{place}/{topic}")
    start = page.index('<section class="trust"')
    return page[start : page.index("</section>", start)]


class Steps(unittest.TestCase):
    def test_no_step_carries_the_mark_of_an_expert_s_review(self) -> None:
        for built in built_sites():
            for path in (".", "join", "about"):
                marks = STEP_MARKS.findall(support.page(built, path))
                with self.subTest(site=built.name, page=path):
                    self.assertGreaterEqual(len(marks), 3)
                    self.assertFalse([mark for mark in marks if EXPERT_MARK in mark])
                    self.assertIn("glyph-L2", marks[-1])

    def test_the_second_reading_makes_the_cell_done_and_the_expert_is_optional(self) -> None:
        for built in built_sites():
            home, about = support.page(built, "."), support.page(built, "about")
            with self.subTest(site=built.name):
                self.assertIn("When the two readings agree, the cell is done.", home)
                self.assertIn("A named expert’s review is an optional extra.", home)
                self.assertIn("When the two readings agree, the cell is done, and", about)
                self.assertIn("optional extra, and the cell is done without it.", about)
                self.assertIn("the cell is done and the dot lights.", support.page(built, "join"))

    def test_no_page_makes_the_expert_the_step_after_the_second_reading(self) -> None:
        for built in built_sites():
            for path in sorted(built.rglob("*.html")):
                page = path.read_text(encoding="utf-8")
                for words in REQUIRED:
                    self.assertNotIn(words, page, path)

    def test_a_place_s_page_says_when_its_cells_are_done(self) -> None:
        page = support.page(support.demo_site(), "jurisdictions/ES")
        self.assertIn("After the second reading the cell is done.", page)
        self.assertIn("An expert’s review is an optional extra.", page)


class Notes(unittest.TestCase):
    def test_the_note_of_two_readings_says_done_and_the_expert_s_says_extra(self) -> None:
        self.assertIn("That makes a cell done.", cells.LEVEL_NOTES["L2"])
        self.assertIn("That makes a cell done.", cells.READ_TWICE)
        self.assertIn("That review is an extra", cells.LEVEL_NOTES["L3"])
        self.assertIn("a cell is done at two independent readings", cells.LEVEL_NOTES["L3"])
        for state in ("merged", "L1"):
            self.assertNotIn("done", cells.LEVEL_NOTES[state])

    def test_about_gives_each_level_its_note_and_names_the_expert_s_mark_once(self) -> None:
        page = support.page(support.demo_site(), "about")
        for state in ("merged", "L1", "L2", "L3"):
            more = f" {cells.SECOND_READING}" if state == "L2" else ""
            self.assertIn(
                f'<span class="state-words">{dots.STATE_LABELS[state]}</span>'
                f'<span class="level-note">{cells.LEVEL_NOTES[state]}{more}</span>',
                page,
            )
        self.assertEqual(page.count(EXPERT_MARK), 1)


class CellPages(unittest.TestCase):
    def test_a_cell_s_page_says_done_as_the_export_does(self) -> None:
        held = support.site(made_up=True).export.cells
        seen = set()
        for cell in held.values():
            trust = cell["trust"]
            level, done = trust["level"], trust["done"]
            block = trust_block(cell)
            by_a_model = trust["rests_on"] == "dual-model"
            note = cells.READ_TWICE if by_a_model else cells.LEVEL_NOTES[level]
            self.assertIn(f"<p>{note}", block, cell["cell"])
            self.assertEqual(
                cells.HELD_BACK in block, level in ("L2", "L3") and not done, cell["cell"]
            )
            seen.add((level, done))
        self.assertEqual(
            seen, {("L1", False), ("L2", True), ("L2", False), ("L3", True), ("L3", False)}
        )

    def test_a_cell_with_no_level_is_not_said_to_be_done_or_held_back(self) -> None:
        cell = support.site(made_up=False).export.cells["ZZ:labor.minimum-wage"]
        self.assertIsNone(cell["trust"]["level"])
        shown = str(cells.trust(cell))
        self.assertIn(cells.LEVEL_NOTES["merged"], shown)
        self.assertNotIn(cells.HELD_BACK, shown)
        self.assertNotIn("done", shown)


if __name__ == "__main__":
    unittest.main()
