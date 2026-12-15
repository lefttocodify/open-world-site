"""Tests of how the site says what a level rests on.

A cell is at L2 after a second reading: a cross-read, by an account that did not
write it, or a dual-model reading from a maintainer's own account, with a model
other than the one that wrote it. Which one the level rests on is the export's
`rests_on`, and whether a dual-model reading raises its revision is the ledger's
`raises`. The site works out neither. It says the difference in words, and a
cell is done either way. A file without the keys is shown as it was before them.
"""

# The pages' words use the typographic apostrophe, which this rule takes for a slip.
# ruff: noqa: RUF001

from __future__ import annotations

import copy
import unittest
from typing import Any

import support
from sitelib import contracts, dots
from sitelib.pages import cell as cells

RESTS = "Second reading by a model"
REST_BADGE = f'<span class="badge rests-dual-model">{RESTS}</span>'
MARK_BADGE = '<span class="badge badge-dual-model">Dual-model</span>'
KIND_BADGE = '<span class="badge review-dual-model">Dual-model reading</span>'
CROSS_BADGE = '<span class="badge review-cross-read">Cross-read</span>'
RAISED_BADGE = f'<span class="badge">{cells.RAISED_ROW}</span>'
NEW_WORDS = (
    cells.READ_TWICE,
    cells.BY_A_MODEL,
    cells.MODEL_MARK,
    cells.MODEL_READ,
    cells.RAISED,
    cells.COUNTS_TOO,
    cells.NO_LEVEL,
    cells.RAISED_ROW,
    RESTS,
)
"""Every sentence and badge that only a file with the keys can bring to a page."""


def made_up() -> dict[str, dict[str, Any]]:
    """Return the made-up cell files, by cell id."""
    return support.site(made_up=True).export.cells


def kind_of(cell: dict[str, Any]) -> tuple[str, str | None, bool | None]:
    """Return a cell's level, what it rests on, and what its second model's entry says."""
    raises = [e.get("raises") for e in cell["contributors"] if e["role"] == "second-model"]
    return cell["trust"]["level"], cell["trust"]["rests_on"], raises[0] if raises else None


def one(level: str, rests_on: str | None, raises: bool | None) -> dict[str, Any]:
    """Return a made-up cell of a real place, of one kind."""
    found = next(
        cell
        for cell in made_up().values()
        if kind_of(cell) == (level, rests_on, raises) and not cell["invented"]
    )
    return copy.deepcopy(found)


def page_of(cell: dict[str, Any]) -> str:
    """Return a made-up cell's page."""
    place, topic = str(cell["cell"]).split(":")
    return support.page(support.demo_site(), f"cells/{place}/{topic}")


def trust_block(cell: dict[str, Any]) -> str:
    """Return the part of a made-up cell's page that says how far it has been read."""
    page = page_of(cell)
    start = page.index('<section class="trust"')
    return page[start : page.index("</section>", start)]


def card(cell: dict[str, Any]) -> str:
    """Return a made-up cell's card on its place's page."""
    place, topic = str(cell["cell"]).split(":")
    page = support.page(support.demo_site(), f"jurisdictions/{place}")
    start = page.index(f'id="{topic}"')
    return page[start : page.index("</li>", start)]


def without_the_keys(cell: dict[str, Any]) -> dict[str, Any]:
    """Return a cell file as an export wrote it before the keys."""
    old = copy.deepcopy(cell)
    del old["trust"]["rests_on"]
    for entry in old["contributors"]:
        entry.pop("raises", None)
    return old


class Contract(unittest.TestCase):
    def test_a_cell_file_may_say_what_its_level_rests_on(self) -> None:
        cell = one("L2", "dual-model", True)
        cell.pop("fixture")
        for value in ("cross-read", "dual-model", "expert", None):
            cell["trust"]["rests_on"] = value
            self.assertEqual(contracts.errors(contracts.CELL, cell), [], value)
        cell["trust"]["rests_on"] = "second-model"
        self.assertNotEqual(contracts.errors(contracts.CELL, cell), [])
        self.assertEqual(contracts.errors(contracts.CELL, without_the_keys(cell)), [])

    def test_an_entry_of_the_ledger_may_say_whether_its_reading_raises(self) -> None:
        cell = one("L2", "dual-model", True)
        cell.pop("fixture")
        entry = next(e for e in cell["contributors"] if e["role"] == "second-model")
        for value in (True, False):
            entry["raises"] = value
            self.assertEqual(contracts.errors(contracts.CELL, cell), [], value)
        entry["raises"] = "yes"
        self.assertNotEqual(contracts.errors(contracts.CELL, cell), [])

    def test_the_board_and_the_matrix_may_say_it_too(self) -> None:
        board = support.read(support.real_export() / "board.json")
        entry = next(place for place in board["jurisdictions"] if place["cells"])["cells"][0]
        matrix = next(
            support.read(path)
            for path in support.data_files(support.real_export() / "matrix")
            if support.read(path)["rows"]
        )
        for value in ("cross-read", "dual-model", "expert", None):
            entry["rests_on"] = matrix["rows"][0]["trust"]["rests_on"] = value
            self.assertEqual(contracts.errors(contracts.BOARD, board), [], value)
            self.assertEqual(contracts.errors(contracts.MATRIX, matrix), [], value)
        entry["rests_on"] = matrix["rows"][0]["trust"]["rests_on"] = "second-model"
        self.assertNotEqual(contracts.errors(contracts.BOARD, board), [])
        self.assertNotEqual(contracts.errors(contracts.MATRIX, matrix), [])

    def test_the_real_export_in_the_fixture_was_written_before_the_keys(self) -> None:
        for path in support.data_files(support.real_export()):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn('"rests_on"', text, path.name)
            self.assertNotIn('"raises"', text, path.name)


class MadeUp(unittest.TestCase):
    def test_it_holds_each_kind_of_second_reading(self) -> None:
        kinds = {kind_of(cell) for cell in made_up().values()}
        self.assertEqual(
            kinds,
            {
                ("L1", None, None),
                ("L1", None, False),
                ("L2", "cross-read", None),
                ("L2", "cross-read", True),
                ("L2", "dual-model", True),
                ("L3", "expert", None),
            },
        )

    def test_a_reading_is_listed_marked_and_recorded_together(self) -> None:
        for cell in made_up().values():
            listed = "dual-model" in {review["kind"] for review in cell["reviews"]}
            recorded = any(e["role"] == "second-model" for e in cell["contributors"])
            self.assertEqual("dual-model" in cell["trust"]["marks"], listed, cell["cell"])
            self.assertEqual(recorded, listed, cell["cell"])

    def test_a_level_on_a_dual_model_reading_has_no_cross_read(self) -> None:
        for cell in made_up().values():
            if cell["trust"]["rests_on"] == "dual-model":
                self.assertEqual({r["kind"] for r in cell["reviews"]}, {"dual-model"})
                self.assertNotIn("reviewer", {e["role"] for e in cell["contributors"]})

    def test_the_board_and_the_matrix_say_what_the_cell_file_says(self) -> None:
        site = support.site(made_up=True)
        on_board = {
            cell["cell"]: cell["rests_on"]
            for place in site.export.board["jurisdictions"]
            for cell in place["cells"]
        }
        self.assertIn(None, on_board.values())
        for key, cell in site.export.cells.items():
            self.assertEqual(on_board[key], cell["trust"]["rests_on"], key)
            matrix = site.export.matrices[cell["topic"], cell["topic_version"]]
            row = next(row for row in matrix["rows"] if row["cell"] == key)
            self.assertEqual(row["trust"]["rests_on"], cell["trust"]["rests_on"], key)

    def test_what_a_level_rests_on_changes_no_count(self) -> None:
        for cell in made_up().values():
            trust = cell["trust"]
            if trust["level"] == "L2" and not {"partial", "disputed"} & set(trust["flags"]):
                self.assertTrue(trust["done"], cell["cell"])


class CellPage(unittest.TestCase):
    def test_at_l2_on_a_cross_read_the_note_is_what_it_was(self) -> None:
        for raises in (None, True):
            block = trust_block(one("L2", "cross-read", raises))
            self.assertIn(f"<p>{cells.LEVEL_NOTES['L2']}", block)
            self.assertNotIn(cells.READ_TWICE, block)
            self.assertNotIn(cells.BY_A_MODEL, block)
            self.assertNotIn(cells.RAISED, block)

    def test_at_l2_on_a_dual_model_reading_the_note_says_whose_the_second_reading_is(self) -> None:
        block = trust_block(one("L2", "dual-model", True))
        self.assertIn(dots.STATE_LABELS["L2"], block)
        self.assertIn('class="trust-level state-L2"', block)
        self.assertIn(f"<p>{cells.READ_TWICE}", block)
        self.assertIn(f"<p>{cells.BY_A_MODEL}</p>", block)
        self.assertNotIn(cells.LEVEL_NOTES["L2"], block)

    def test_the_note_says_plainly_what_the_second_reading_is_and_is_not(self) -> None:
        for words in (
            "by a second model",
            "a maintainer’s own account",
            "a different model from the one that wrote the cell",
            "No reader from another account has read this cell yet.",
        ):
            self.assertIn(words, cells.BY_A_MODEL)

    def test_such_a_cell_is_done_in_the_words_of_any_cell_at_l2(self) -> None:
        done = "That makes a cell done."
        self.assertTrue(cells.LEVEL_NOTES["L2"].endswith(done))
        self.assertTrue(cells.READ_TWICE.endswith(done))
        for text in (cells.READ_TWICE, cells.BY_A_MODEL):
            for lesser in ("only", "merely", "just", "but", "provisional", "draft"):
                self.assertNotIn(lesser, text.lower().split())

    def test_it_is_held_back_as_any_cell_at_l2_is_and_by_the_export_s_done(self) -> None:
        seen = set()
        for cell in made_up().values():
            if cell["trust"]["rests_on"] != "dual-model":
                continue
            done = cell["trust"]["done"]
            self.assertEqual(cells.HELD_BACK in trust_block(cell), not done, cell["cell"])
            seen.add(done)
        self.assertEqual(seen, {True, False})

    def test_the_line_of_the_reading_that_raised_the_level_says_so(self) -> None:
        cell = one("L2", "dual-model", True)
        (review,) = cell["reviews"]
        self.assertIn(
            f"{KIND_BADGE} Review {review['number']}. {cells.MODEL_READ} {cells.RAISED}</li>",
            trust_block(cell),
        )

    def test_beside_a_cross_read_the_reading_counts_and_is_not_what_the_level_rests_on(
        self,
    ) -> None:
        block = trust_block(one("L2", "cross-read", True))
        self.assertIn(f"{cells.MODEL_READ} {cells.COUNTS_TOO}</li>", block)
        self.assertIn(cells.REVIEW_NOTES["cross-read"], block)
        self.assertNotIn(cells.RAISED, block)

    def test_a_reading_that_does_not_raise_says_that_it_gives_no_level(self) -> None:
        cell = one("L1", None, False)
        block = trust_block(cell)
        self.assertIn('class="trust-level state-L1"', block)
        self.assertIn(f"<p>{cells.LEVEL_NOTES['L1']}</p>", block)
        self.assertIn(f"{cells.MODEL_READ} {cells.NO_LEVEL}</li>", block)
        for words in (cells.RAISED, cells.COUNTS_TOO, cells.BY_A_MODEL, "done"):
            self.assertNotIn(words, block)

    def test_a_reading_of_an_earlier_revision_says_which_and_gives_the_cell_no_level(
        self,
    ) -> None:
        cell = one("L2", "dual-model", True)
        cell["trust"].update(level="L1", rests_on=None, done=False, revision=2, marks=[])
        shown = str(cells.trust(cell))
        self.assertIn(f"{cells.MODEL_READ} {cells.RAISED_EARLIER.format(read=1)}</li>", shown)
        self.assertIn("It raised revision 1 to L2, and the cell has been changed since.", shown)
        self.assertIn(cells.LEVEL_NOTES["L1"], shown)
        for words in (cells.RAISED, cells.COUNTS_TOO, cells.BY_A_MODEL):
            self.assertNotIn(words, shown)

    def test_a_reading_the_ledger_has_not_decided_is_said_and_no_more(self) -> None:
        cell = one("L1", None, False)
        for entry in cell["contributors"]:
            entry.pop("raises", None)
        self.assertIn(f"{cells.MODEL_READ}</li>", str(cells.trust(cell)))
        cell["contributors"] = []
        self.assertIn(f"{cells.MODEL_READ}</li>", str(cells.trust(cell)))

    def test_with_two_readings_no_line_is_said_to_be_the_one_that_raised(self) -> None:
        cell = one("L2", "dual-model", True)
        (review,) = cell["reviews"]
        cell["reviews"].append({"number": review["number"] + 1, "kind": "dual-model"})
        self.assertIsNone(cells.reading(cell))
        shown = str(cells.trust(cell))
        self.assertEqual(shown.count(f"{cells.MODEL_READ}</li>"), 2)
        self.assertNotIn(cells.RAISED, shown)
        self.assertIn(cells.BY_A_MODEL, shown)
        second = next(e for e in cell["contributors"] if e["role"] == "second-model")
        cell["contributors"].append({**second, "revision": 2, "raises": False})
        self.assertIsNone(cells.reading(cell))
        self.assertEqual(str(cells.record(cell)).count(RAISED_BADGE), 1)

    def test_a_withdrawn_reading_is_no_reading_of_the_cell(self) -> None:
        cell = one("L2", "dual-model", True)
        second = next(e for e in cell["contributors"] if e["role"] == "second-model")
        withdrawn = {**second, "withdrawn": {"commit": "0" * 40, "date": "2026-12-15"}}
        cell["contributors"].append(withdrawn)
        self.assertIs(cells.reading(cell), second)
        self.assertEqual(str(cells.record(cell)).count(RAISED_BADGE), 1)

    def test_the_record_marks_the_entry_whose_reading_raises(self) -> None:
        for raises, marked in ((True, 1), (False, 0)):
            cell = one("L2", "dual-model", True) if raises else one("L1", None, False)
            page = page_of(cell)
            table = page[page.index("<table") : page.index("</table>")]
            self.assertEqual(table.count(RAISED_BADGE), marked)
            self.assertEqual(table.count("Second model"), 1)


class PlacePage(unittest.TestCase):
    def test_the_card_of_a_cell_at_l2_on_a_dual_model_reading_says_so_beside_the_level(
        self,
    ) -> None:
        shown = card(one("L2", "dual-model", True))
        label = f'<span class="state-words">{dots.STATE_LABELS["L2"]}</span>'
        self.assertIn(f'{label}<span class="badges">{REST_BADGE}', shown)
        self.assertEqual(shown.count(RESTS), 1)
        self.assertNotIn(MARK_BADGE, shown)
        self.assertNotIn(KIND_BADGE, shown)
        self.assertIn('class="glyph glyph-L2"', shown)

    def test_the_card_of_a_cell_with_both_readings_names_each_and_no_more(self) -> None:
        shown = card(one("L2", "cross-read", True))
        self.assertEqual(shown.count(MARK_BADGE), 1)
        self.assertEqual(shown.count(CROSS_BADGE), 1)
        self.assertNotIn(RESTS, shown)
        self.assertNotIn(KIND_BADGE, shown)

    def test_the_card_of_a_cell_on_a_cross_read_or_an_expert_gets_no_new_badge(self) -> None:
        for level, rests_on in (("L2", "cross-read"), ("L3", "expert")):
            shown = card(one(level, rests_on, None))
            self.assertNotIn("badge rests-", shown)
            self.assertNotIn(MARK_BADGE, shown)

    def test_a_reading_that_does_not_raise_keeps_the_mark_s_badge(self) -> None:
        shown = card(one("L1", None, False))
        self.assertEqual(shown.count(MARK_BADGE), 1)
        self.assertNotIn(RESTS, shown)
        self.assertIn(dots.STATE_LABELS["L1"], shown)

    def test_the_badge_is_a_badge_as_the_others_are(self) -> None:
        self.assertEqual(set(dots.RESTS_LABELS), {"dual-model"})
        styles = (support.assets(support.demo_site()) / "site.css").read_text(encoding="utf-8")
        self.assertNotIn("rests-", styles)
        sprite = str(dots.sprite())
        self.assertEqual(sprite.count("<symbol"), len(dots.STATES))

    def test_the_legend_says_who_the_second_reading_is_by(self) -> None:
        for built in (support.demo_site(), support.real_site()):
            page = support.page(built, "jurisdictions/ES")
            self.assertEqual(page.count(cells.SECOND_READING), 1)
            self.assertIn(
                f"After the second reading the cell is done. {cells.SECOND_READING} An expert",
                page,
            )


class Compare(unittest.TestCase):
    def test_a_row_at_l2_on_a_dual_model_reading_says_so_beside_the_level(self) -> None:
        cell = one("L2", "dual-model", True)
        page = support.page(support.demo_site(), f"compare/{cell['topic']}")
        start = page.index(f'<tr data-id="{cell["jurisdiction"]}"')
        row = page[start : page.index("</tr>", start)]
        self.assertIn(f'L2<span class="badges">{REST_BADGE}', row)
        other = one("L2", "cross-read", True)
        page = support.page(support.demo_site(), f"compare/{other['topic']}")
        start = page.index(f'<tr data-id="{other["jurisdiction"]}"')
        self.assertNotIn(RESTS, page[start : page.index("</tr>", start)])


class About(unittest.TestCase):
    def test_the_note_of_l2_says_who_the_second_reading_is_by(self) -> None:
        for built in (support.demo_site(), support.real_site()):
            page = support.page(built, "about")
            self.assertEqual(page.count(cells.SECOND_READING), 1)
            self.assertIn(
                f'<span class="level-note">{cells.LEVEL_NOTES["L2"]} {cells.SECOND_READING}</span>',
                page,
            )

    def test_the_sentence_names_both_kinds_of_second_reading(self) -> None:
        self.assertIn("an account that did not write the cell", cells.SECOND_READING)
        self.assertIn("a maintainer’s own account", cells.SECOND_READING)
        self.assertIn("a model other than the one that wrote it", cells.SECOND_READING)


class WithoutTheKeys(unittest.TestCase):
    def test_a_cell_without_the_keys_is_shown_in_the_words_of_before(self) -> None:
        for level, rests_on, raises in (
            ("L2", "dual-model", True),
            ("L2", "cross-read", True),
            ("L1", None, False),
        ):
            cell = without_the_keys(one(level, rests_on, raises))
            shown = str(cells.trust(cell)) + str(cells.record(cell))
            with self.subTest(level=level, rests_on=rests_on):
                self.assertIn(f"<p>{cells.LEVEL_NOTES[level]}</p>", shown)
                self.assertIn(cells.BADGE_NOTES["dual-model"], shown)
                self.assertIn(cells.REVIEW_NOTES["dual-model"], shown)
                for words in NEW_WORDS:
                    self.assertNotIn(words, shown)

    def test_a_card_and_a_row_without_the_key_get_no_badge_for_it(self) -> None:
        self.assertNotIn("rests-", str(dots.badges(["provisional", "dual-model"])))
        self.assertNotIn("rests-", str(dots.badges(["provisional"], rests_on=None)))
        self.assertNotIn("rests-", str(dots.badges(["provisional"], rests_on="cross-read")))
        self.assertNotIn("rests-", str(dots.badges(["provisional"], rests_on="expert")))

    def test_no_page_built_from_the_real_export_says_any_of_the_new_words(self) -> None:
        built = support.real_site()
        for path in sorted(built.rglob("*.html")):
            page = path.read_text(encoding="utf-8")
            for words in NEW_WORDS:
                self.assertNotIn(words, page, path)

    def test_the_real_export_s_readings_are_said_as_before(self) -> None:
        page = support.page(support.real_site(), "cells/ES/gov.legislature.dissolution")
        self.assertEqual(page.count(cells.REVIEW_NOTES["dual-model"]), 2)


if __name__ == "__main__":
    unittest.main()
