"""Tests that the data the site is built from still has the shape the contracts fix.

The three schema files are copies. When a contract changes, a new fixture written by
the real export fails here, before any page breaks.
"""

from __future__ import annotations

import unittest
from pathlib import Path

import support
from sitelib import contracts


def problems(folder: Path) -> list[str]:
    found = []
    for path in support.data_files(folder):
        data = support.read(path)
        contract = str(data.get("schema", "")).partition("/")[0]
        if contract not in contracts.NAMES:
            found.append(f"{path.name}: names no contract the site reads")
            continue
        found += [f"{path.name}: {error}" for error in contracts.errors(contract, data)]
    return found


class Contracts(unittest.TestCase):
    def test_the_real_export_keeps_the_contracts(self) -> None:
        self.assertEqual(problems(support.real_export()), [])

    def test_the_made_up_export_keeps_the_contracts(self) -> None:
        self.assertEqual(problems(support.demo_export()), [])

    def test_a_file_that_breaks_a_contract_is_caught(self) -> None:
        board = support.read(support.real_export() / "board.json")
        board["totals"]["left"] = "many"
        self.assertNotEqual(contracts.errors(contracts.BOARD, board), [])

    def test_a_file_is_held_to_the_contract_for_its_kind_whatever_it_says_it_is(self) -> None:
        board = support.read(support.real_export() / "board.json")
        self.assertEqual(contracts.errors(contracts.BOARD, board), [])
        self.assertNotEqual(contracts.errors(contracts.CELL, board), [])

    def test_the_fixture_s_source_is_recorded(self) -> None:
        built_from = support.read(support.real_export() / "board.json")["built_from"]
        record = (support.TOOLS / "fixtures" / "README.md").read_text(encoding="utf-8")
        self.assertIn(built_from["commit"], record)
        self.assertIn(built_from["texts_pin"]["commit"], record)


if __name__ == "__main__":
    unittest.main()
