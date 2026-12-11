"""Tests for the map of dots: every place has a square of its own, and the file is reproducible."""

from __future__ import annotations

import unittest

import support
from sitelib import tilemap

MAP = support.SOURCE / "map"


class Assignment(unittest.TestCase):
    def test_each_row_gets_a_column_of_its_own_at_the_least_cost(self) -> None:
        self.assertEqual(tilemap.assign([[4, 1, 3], [2, 0, 5], [3, 2, 2]]), [1, 0, 2])


class Tiles(unittest.TestCase):
    def test_no_two_places_share_a_square(self) -> None:
        tiles = tilemap.read(MAP / "tiles.json")
        squares = [tiles.place(place) for place in tiles.places]
        self.assertEqual(len(squares), len(set(squares)))
        for column, row in squares:
            self.assertTrue(0 <= column < tiles.columns and 0 <= row < tiles.rows)

    def test_the_file_is_what_the_coordinates_give(self) -> None:
        computed = tilemap.layout(tilemap.read_coordinates(MAP / "coordinates.json"))
        self.assertEqual(computed, tilemap.read(MAP / "tiles.json"))

    def test_every_place_the_board_counts_has_a_square(self) -> None:
        tiles = tilemap.read(MAP / "tiles.json")
        board = support.read(support.real_export() / "board.json")
        counted = {
            entry["jurisdiction"]
            for entry in board["jurisdictions"]
            if entry["own_law"] and not entry["invented"] and entry["kind"] == "iso-3166-1"
        }
        self.assertEqual(counted - set(tiles.places), set())

    def test_an_unknown_place_is_refused(self) -> None:
        with self.assertRaises(tilemap.TileError):
            tilemap.read(MAP / "tiles.json").place("ZZ")


if __name__ == "__main__":
    unittest.main()
