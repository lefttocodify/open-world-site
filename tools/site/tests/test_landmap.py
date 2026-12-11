"""Tests for the backdrop of the map: land where the polygons are, in the frame of the tiles."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import support
from sitelib import landmap, tilemap

MAP = support.SOURCE / "map"
SQUARE = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0], [0.0, 0.0]]
AFRICA = {
    "features": [
        {
            "geometry": {
                "type": "Polygon",
                "coordinates": [
                    [[-15.0, -30.0], [45.0, -30.0], [45.0, 30.0], [-15.0, 30.0], [-15.0, -30.0]]
                ],
            }
        }
    ]
}
"""A box over most of Africa, as a GeoJSON file of land would hold it."""


class Rings(unittest.TestCase):
    def test_a_point_is_inside_or_outside_a_ring(self) -> None:
        self.assertTrue(landmap.inside(5.0, 5.0, SQUARE))
        self.assertFalse(landmap.inside(15.0, 5.0, SQUARE))
        self.assertFalse(landmap.inside(5.0, -1.0, SQUARE))

    def test_a_source_that_is_not_polygons_is_refused(self) -> None:
        with self.assertRaises(landmap.LandError):
            landmap.rings({"features": [{"geometry": {"type": "Point", "coordinates": [0, 0]}}]})
        with self.assertRaises(landmap.LandError):
            landmap.rings({"features": []})


class Scale(unittest.TestCase):
    def test_the_way_back_finds_the_value_a_scale_draws(self) -> None:
        place = landmap.scale([0.0, 1.0, 2.0, 50.0, 100.0], 0.15, 37)
        for value in (0.5, 2.0, 30.0, 99.0):
            self.assertAlmostEqual(landmap.back(place, place(value), 0.0, 100.0), value)


class Raster(unittest.TestCase):
    def test_land_is_drawn_under_the_places_that_stand_on_it(self) -> None:
        coordinates = tilemap.read_coordinates(MAP / "coordinates.json")
        tiles = tilemap.read(MAP / "tiles.json")
        land = landmap.raster(coordinates, AFRICA)
        self.assertEqual((land.columns, land.rows), (tiles.columns * 3, tiles.rows * 3))
        self.assertGreater(land.count(), 0)
        # Chad is in the middle of the box, and Japan and Brazil are far outside it.
        spread = 4 * land.fine
        column, row = (land.fine * part + land.fine // 2 for part in tiles.place("TD"))
        near = [
            land.squares[y][x]
            for y in range(row - spread, row + spread + 1)
            for x in range(column - spread, column + spread + 1)
        ]
        self.assertGreater(sum(near), len(near) // 2)
        for far in ("JP", "BR"):
            column, row = (land.fine * part + land.fine // 2 for part in tiles.place(far))
            self.assertFalse(land.squares[row][column], far)


class File(unittest.TestCase):
    def test_the_file_is_on_the_grid_of_the_tiles(self) -> None:
        land = landmap.read(MAP / "land.json")
        tiles = tilemap.read(MAP / "tiles.json")
        self.assertEqual(land.fine, landmap.FINE)
        self.assertEqual((land.columns, land.rows), (tiles.columns * 3, tiles.rows * 3))
        self.assertGreater(land.count(), 0)
        self.assertLess(land.count(), land.columns * land.rows // 2)

    def test_writing_and_reading_give_the_same_grid(self) -> None:
        land = landmap.read(MAP / "land.json")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "land.json"
            landmap.write(land, "a source", path)
            self.assertEqual(landmap.read(path), land)

    def test_a_grid_that_does_not_divide_into_tiles_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "land.json"
            for text in ('{"fine": 3, "rows": ["#..", "#."]}', '{"fine": 3, "rows": ["#.."]}', "{"):
                path.write_text(text, encoding="utf-8")
                with self.assertRaises(landmap.LandError):
                    landmap.read(path)

    def test_the_drawing_has_one_dot_for_each_square_of_land(self) -> None:
        land = landmap.read(MAP / "land.json")
        drawing = landmap.drawing(land)
        self.assertEqual(drawing.count("h0"), land.count())
        self.assertNotIn("http://www.w3.org/1999", drawing)
        self.assertNotIn("<script", drawing)


if __name__ == "__main__":
    unittest.main()
