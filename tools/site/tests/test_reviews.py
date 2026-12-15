"""Tests of how the site says whether a cell has been reviewed, and how.

A cell file lists its reviews, each with its kind. A kind is a badge and a
sentence beside the cell's state, and never the state: a level is the ledger's.
The real export in the fixture was written before a dual-model reading could
give a level, and says of none what a level rests on: its readings are said to
give no level. `test_rests_on.py` holds the pages to a file that says it.
"""

from __future__ import annotations

import copy
import re
import unittest
from typing import Any

import support
from sitelib import dots, jsonschema
from sitelib.pages import cell as cells

PLACE = "ES"
EXAMPLE = "ZZ:labor.minimum-wage"
"""The worked example, which a second account read: its review is a cross-read."""
LEVEL_WORDS = ("L1", "L2", "L3", "Kernel-checked", "independent readings", "named expert")


def spanish() -> dict[str, dict[str, Any]]:
    """Return Spain's cell files in the fixture, by cell id."""
    held = support.site(made_up=False).export.cells
    return {key: cell for key, cell in held.items() if cell["jurisdiction"] == PLACE}


def trust_block(cell: dict[str, Any]) -> str:
    """Return the part of a built cell's page that says how far it has been read."""
    place, topic = str(cell["cell"]).split(":")
    page = support.page(support.real_site(), f"cells/{place}/{topic}")
    start = page.index('<section class="trust"')
    return page[start : page.index("</section>", start)]


def card(page: str, topic: str) -> str:
    """Return one topic's card on a place's page."""
    start = page.index(f'id="{topic}"')
    return page[start : page.index("</li>", start)]


class Contract(unittest.TestCase):
    def test_a_cell_file_must_list_its_reviews(self) -> None:
        validator = jsonschema.Validator(support.read(support.SCHEMAS / "cell.schema.json"))
        cell = copy.deepcopy(support.site(made_up=False).export.cells[EXAMPLE])
        self.assertEqual(validator.errors(cell), [])
        cell["reviews"] = [{"number": 12, "kind": "expert"}]
        self.assertNotEqual(validator.errors(cell), [])
        del cell["reviews"]
        self.assertNotEqual(validator.errors(cell), [])

    def test_the_fixture_holds_cells_with_each_kind_and_with_none(self) -> None:
        kinds = [
            {review["kind"] for review in cell["reviews"]}
            for cell in support.site(made_up=False).export.cells.values()
        ]
        self.assertIn(set(), kinds)
        self.assertIn({"dual-model"}, kinds)
        self.assertIn({"cross-read"}, kinds)
        self.assertEqual(set(dots.REVIEW_LABELS), set().union(*kinds))
        self.assertEqual(set(cells.REVIEW_NOTES), set(dots.REVIEW_LABELS))


class CellPage(unittest.TestCase):
    def test_each_review_is_a_badge_with_its_number_and_what_its_kind_means(self) -> None:
        for cell in spanish().values():
            block = trust_block(cell)
            for review in cell["reviews"]:
                self.assertIn(
                    f'<span class="badge review-{review["kind"]}">'
                    f"{dots.REVIEW_LABELS[review['kind']]}</span> Review {review['number']}. ",
                    block,
                )
            self.assertEqual(block.count(" Review "), len(cell["reviews"]), cell["cell"])
            self.assertEqual(cells.NO_REVIEW in block, not cell["reviews"], cell["cell"])
            self.assertEqual(cells.ANY_REVISION in block, bool(cell["reviews"]), cell["cell"])

    def test_a_dual_model_reading_is_not_shown_as_a_level(self) -> None:
        read = [c for c in spanish().values() if c["reviews"]]
        self.assertTrue(read)
        for cell in read:
            self.assertIsNone(cell["trust"]["level"])
            block = trust_block(cell)
            self.assertIn('class="trust-level state-merged"', block)
            self.assertIn(dots.STATE_LABELS["merged"], block)
            self.assertIn("gives no level", block)
            for words in LEVEL_WORDS:
                self.assertNotIn(words, block, cell["cell"])

    def test_a_cross_read_is_said_without_a_level_too(self) -> None:
        cell = support.site(made_up=False).export.cells[EXAMPLE]
        self.assertEqual([review["kind"] for review in cell["reviews"]], ["cross-read"])
        block = trust_block(cell)
        self.assertIn("An account that did not write the cell read it.", block)
        self.assertIn('class="trust-level state-merged"', block)
        for words in LEVEL_WORDS:
            self.assertNotIn(words, block)

    def test_two_reviews_of_one_kind_are_two_lines(self) -> None:
        cell = copy.deepcopy(next(c for c in spanish().values() if not c["reviews"]))
        cell["reviews"] = [
            {"number": 7, "kind": "dual-model"},
            {"number": 9, "kind": "dual-model"},
        ]
        shown = str(cells.trust(cell))
        self.assertIn(" Review 7. ", shown)
        self.assertIn(" Review 9. ", shown)
        self.assertEqual(shown.count('class="badge review-dual-model"'), 2)
        self.assertNotIn(cells.NO_REVIEW, shown)


class PlacePage(unittest.TestCase):
    def test_a_card_carries_a_badge_for_each_kind_of_review_its_cell_has(self) -> None:
        page = support.page(support.real_site(), f"jurisdictions/{PLACE}")
        for cell in spanish().values():
            shown = card(page, str(cell["topic"]))
            kinds = {review["kind"] for review in cell["reviews"]}
            for kind, label in dots.REVIEW_LABELS.items():
                badge = f'<span class="badge review-{kind}">{label}</span>'
                self.assertEqual(shown.count(badge), int(kind in kinds), cell["cell"])

    def test_a_reviewed_cell_keeps_the_glyph_and_the_words_of_its_state(self) -> None:
        page = support.page(support.real_site(), f"jurisdictions/{PLACE}")
        self.assertEqual(set(re.findall(r'<li class="card state-([^"]+)"', page)), {"merged"})
        self.assertEqual(set(re.findall(r'class="tile state-([^"]+)"', page)), {"merged"})
        for cell in spanish().values():
            shown = card(page, str(cell["topic"]))
            self.assertIn(f'<span class="state-words">{dots.STATE_LABELS["merged"]}</span>', shown)
            self.assertIn('class="glyph glyph-merged"', shown)

    def test_an_open_cell_has_no_badge_of_a_review(self) -> None:
        page = support.page(support.real_site(), "jurisdictions/PT")
        self.assertNotIn("badge review-", page)


class Badges(unittest.TestCase):
    def test_a_kind_is_shown_once_and_after_the_flags_and_marks(self) -> None:
        twice = [{"number": 7, "kind": "dual-model"}, {"number": 9, "kind": "dual-model"}]
        shown = str(dots.badges(["partial", "provisional"], twice))
        self.assertEqual(shown.count("Dual-model reading"), 1)
        self.assertLess(shown.index("Provisional"), shown.index("Dual-model reading"))

    def test_the_ledger_s_mark_stands_for_the_same_reading(self) -> None:
        both = [{"number": 7, "kind": "dual-model"}, {"number": 9, "kind": "cross-read"}]
        shown = str(dots.badges(["provisional", "dual-model"], both))
        self.assertEqual(shown.count("Dual-model"), 1)
        self.assertNotIn("Dual-model reading", shown)
        self.assertIn("Cross-read", shown)

    def test_without_reviews_the_badges_are_the_flags_and_marks(self) -> None:
        self.assertNotIn("review-", str(dots.badges(["stale"])))


if __name__ == "__main__":
    unittest.main()
