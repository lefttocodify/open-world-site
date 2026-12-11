"""Tests for the made-up export: it says that it is made up, and its counts agree."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from typing import Any, ClassVar

import demo
import support

LEVELS = ("L1", "L2", "L3")


class MadeUp(unittest.TestCase):
    def test_every_file_says_that_it_is_made_up(self) -> None:
        for path in support.data_files(support.demo_export()):
            self.assertEqual(support.read(path).get("fixture"), demo.FIXTURE, path.name)

    def test_no_file_of_the_real_export_says_so(self) -> None:
        for path in support.data_files(support.real_export()):
            self.assertNotIn("fixture", support.read(path), path.name)

    def test_the_same_seed_gives_the_same_files(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            demo.write(support.real_export(), Path(folder), places=support.PLACES)
            for path in support.data_files(support.demo_export()):
                again = Path(folder) / path.relative_to(support.demo_export())
                self.assertEqual(path.read_bytes(), again.read_bytes(), path.name)

    def test_no_file_holds_a_source_of_a_real_place(self) -> None:
        board = support.read(support.real_export() / "board.json")
        invented = {e["jurisdiction"] for e in board["jurisdictions"] if e["invented"]}
        real = [
            support.read(path)
            for path in support.data_files(support.real_export() / "cells")
            if not support.read(path)["invented"]
        ]
        self.assertTrue(real)
        quoted = {source["text_sha256"] for cell in real for source in cell["sources"]}
        cells = [support.read(path) for path in support.data_files(support.demo_export() / "cells")]
        self.assertGreater(len(cells), len(invented))
        for cell in cells:
            for source in cell["sources"]:
                self.assertIn(source["jurisdiction"], invented, cell["cell"])
                self.assertNotIn(source["text_sha256"], quoted, cell["cell"])

    def test_a_folder_that_holds_something_is_refused(self) -> None:
        with self.assertRaises(demo.DemoError):
            demo.write(support.real_export(), support.real_export())


class Counts(unittest.TestCase):
    board: ClassVar[dict[str, Any]]
    counted: ClassVar[list[dict[str, Any]]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.board = support.read(support.demo_export() / "board.json")
        cls.counted = [
            cell
            for place in cls.board["jurisdictions"]
            for cell in place["cells"]
            if cell["in_total"]
        ]

    def test_the_totals_agree_with_the_cells(self) -> None:
        totals = self.board["totals"]
        done = sum(cell["done"] for cell in self.counted)
        self.assertGreater(done, 0)
        self.assertEqual(totals["done"], done)
        self.assertEqual(totals["left"], totals["cells"] - done)
        self.assertEqual(totals["cells"], len(self.counted))
        for level in LEVELS:
            at_level = sum(cell["state"] == level for cell in self.counted)
            self.assertEqual(totals["levels"][level.lower()], at_level)
        states = {cell["state"] for cell in self.counted}
        self.assertEqual(states, {"open", "blocked", *LEVELS})

    def test_a_cell_at_one_reading_is_never_done(self) -> None:
        for cell in self.counted:
            if cell["done"]:
                self.assertIn(cell["state"], ("L2", "L3"), cell["cell"])

    def test_each_place_s_progress_is_its_done_cells(self) -> None:
        for place in self.board["jurisdictions"]:
            done = sum(cell["done"] for cell in place["cells"] if cell["scope_known"])
            self.assertEqual(place["progress"]["count"], done, place["jurisdiction"])

    def test_each_matrix_agrees_with_the_board(self) -> None:
        for topic in self.board["topics"]:
            path = f"matrix/{topic['topic']}/{topic['topic_version']}.json"
            matrix = support.read(support.demo_export() / path)
            rows = [row for row in matrix["rows"] if row["in_total"]]
            self.assertEqual(len(rows), topic["merged"], topic["topic"])
            self.assertEqual(matrix["coverage"]["covered"], topic["merged"], topic["topic"])
            self.assertEqual(matrix["coverage"]["done"], topic["done"], topic["topic"])

    def test_the_invented_places_stay_outside_every_count(self) -> None:
        for place in self.board["jurisdictions"]:
            if place["invented"]:
                self.assertFalse(any(cell["in_total"] for cell in place["cells"]))


if __name__ == "__main__":
    unittest.main()
