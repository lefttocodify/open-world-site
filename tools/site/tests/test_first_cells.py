"""Tests of the first cells of a real place in the real export: Spain's, merged with no level.

The fixture is the real export at one commit, and these are the cells of real law
it holds: one for each of the 43 launch topics. The sources of the first two to
merge are articles of a constitution, which have no title.
"""

from __future__ import annotations

import re
import unittest
from typing import Any

import support
from sitelib import dots
from sitelib.pages import home

PLACE = "ES"
TOPICS = 43
CELLS = ("ES:gov.head-of-state.selection", "ES:gov.head-of-state.term-limit")
"""The two whose every source is an article of the Constitution."""


def spain() -> dict[str, Any]:
    """Return the board's entry for Spain."""
    board = support.read(support.real_export() / "board.json")
    found: dict[str, Any] = next(e for e in board["jurisdictions"] if e["jurisdiction"] == PLACE)
    return found


def merged() -> list[str]:
    """Return the ids of Spain's merged cells, as the board lists them."""
    return [cell["cell"] for cell in spain()["cells"] if cell["state"] != "open"]


def cell_file(cell_id: str) -> dict[str, Any]:
    place, topic = cell_id.split(":")
    return support.read(support.real_export() / "cells" / place / f"{topic}.json")


def cell_page(cell_id: str) -> str:
    place, topic = cell_id.split(":")
    return support.page(support.real_site(), f"cells/{place}/{topic}")


class Export(unittest.TestCase):
    def test_the_fixture_holds_a_cell_of_real_law_for_each_launch_topic(self) -> None:
        self.assertEqual(len(merged()), TOPICS)
        self.assertLessEqual(set(CELLS), set(merged()))
        for cell_id in merged():
            cell = cell_file(cell_id)
            self.assertEqual(cell["cell"], cell_id)
            self.assertFalse(cell["invented"])
            self.assertTrue(cell["sources"])

    def test_the_board_counts_them_and_no_topic_done(self) -> None:
        board = support.read(support.real_export() / "board.json")
        self.assertEqual({cell["state"] for cell in spain()["cells"]}, {"merged"})
        self.assertEqual(spain()["merged_cells"], TOPICS)
        self.assertEqual(spain()["progress"], {"count": 0, "of": TOPICS})
        self.assertEqual(board["totals"]["merged_cells"], TOPICS)
        self.assertEqual(board["totals"]["jurisdictions"]["with_merged_cells"], 1)
        self.assertEqual(dots.standing(spain()), ("started", "Merged, level not recorded yet"))

    def test_no_source_of_the_first_two_has_a_title(self) -> None:
        for cell_id in CELLS:
            for source in cell_file(cell_id)["sources"]:
                self.assertIsNone(source["title"], source["provision"])


class Pages(unittest.TestCase):
    def test_the_map_draws_spain_as_a_ring_and_says_why(self) -> None:
        page = support.page(support.real_site(), ".")
        tile = re.search(rf'<a class="([^"]*)"[^>]*data-id="{PLACE}"[^>]*>.*?</a>', page, re.S)
        assert tile is not None
        self.assertEqual(tile[1], "tile started")
        self.assertIn("Spain: 0 of 43 done. Merged, level not recorded yet", tile[0])
        self.assertIn(f'data-merged="{TOPICS}"', tile[0])

    def test_the_worked_example_is_no_longer_ahead_of_the_first_real_cell(self) -> None:
        page = support.page(support.real_site(), ".")
        self.assertIn(home.EXAMPLE_LINES[True], page)
        self.assertNotIn(home.EXAMPLE_LINES[False], page)

    def test_spain_s_page_links_to_each_cell_and_leaves_none_to_write(self) -> None:
        page = support.page(support.real_site(), f"jurisdictions/{PLACE}")
        for cell_id in merged():
            topic = cell_id.split(":")[1]
            self.assertIn(f'href="../../cells/{PLACE}/{topic}/">Read the cell</a>', page)
        self.assertEqual(page.count(">Read the cell</a>"), TOPICS)
        self.assertNotIn("Not written yet.", page)
        self.assertIn('<p class="tally-number">0</p>', page)
        self.assertIn(f"of {TOPICS} topics done", page)

    def test_each_untitled_source_is_headed_by_its_provision(self) -> None:
        for cell_id in CELLS:
            page = cell_page(cell_id)
            listed = page[page.index('<li class="source"') :]
            for source in cell_file(cell_id)["sources"]:
                heading = f'<h3><span class="provision">{source["provision"]}</span></h3>'
                self.assertEqual(listed.count(heading), 1, source["provision"])

    def test_no_page_of_a_cell_shows_a_word_for_nothing(self) -> None:
        """Hold every page to it, but for an answer's own "None", which says a part is empty."""
        for cell_id in merged():
            page = cell_page(cell_id).replace('<span class="none">None</span>', "")
            self.assertNotIn("<h3></h3>", page)
            self.assertNotIn("<h3>None</h3>", page)
            self.assertNotRegex(page, r">\s*(?:None|null)\s*<")
            self.assertNotRegex(page, r"<a\b[^>]*>\s*</a>")
            self.assertNotIn('href=""', page)

    def test_a_cell_s_page_says_that_no_record_is_in_the_data(self) -> None:
        for cell_id in merged():
            self.assertEqual(cell_file(cell_id)["contributors"], [])
            page = cell_page(cell_id)
            self.assertIn("the data files do not carry its entries yet", page)
            self.assertIn("Merged, level not recorded yet", page)

    def test_compare_shows_spain_s_answer_beside_the_open_places(self) -> None:
        for cell_id in merged():
            topic = cell_id.split(":")[1]
            page = support.page(support.real_site(), f"compare/{topic}")
            self.assertIn(f"cells/{PLACE}/{topic}/", page)
            self.assertNotIn("No cell of this topic is merged for a real jurisdiction", page)


if __name__ == "__main__":
    unittest.main()
