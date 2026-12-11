"""Turn land polygons into the backdrop of the map of tiles: a fine grid of land and sea.

The map of tiles moves every jurisdiction a little, so that crowded regions get
room. The backdrop is drawn in the same frame: each square of the fine grid is
taken back to the longitude and latitude it stands for, and is land if that point
lies inside a land polygon. Land against sea is not a border, and says nothing
about whose land it is.

The polygons are Natural Earth's, in the public domain. `site/map/land.json` holds
the grid, and `tools/site/make_land.py` writes it again from the source file.
"""

from __future__ import annotations

import bisect
import itertools
import json
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sitelib import tilemap

FINE = 3
"""How many squares of the backdrop lie along one tile of the map."""
STEPS = 60
"""How many halvings find the longitude or latitude of a square: more than a float holds."""
DOT = "#d3cee3"
"""The colour of a dot of land: the unlit colour, mixed halfway into the paper."""
DOT_WIDTH = 0.42
"""How wide a dot of land is, in squares of the backdrop."""
WORLD = 360.0
MOST_LATITUDE = 89.0

Ring = Sequence[Sequence[float]]


class LandError(Exception):
    """The land file or the source it is made from cannot be used."""


@dataclass(frozen=True)
class Land:
    """The backdrop: a grid FINE times as fine as the tiles, true where there is land."""

    columns: int
    rows: int
    fine: int
    squares: tuple[tuple[bool, ...], ...]

    def count(self) -> int:
        """Return how many squares are land."""
        return sum(sum(row) for row in self.squares)


def miller(latitude: float) -> float:
    """Return how far down Miller's projection draws a latitude: less for the north."""
    return -1.25 * math.log(math.tan(math.pi / 4 + 0.4 * math.radians(latitude)))


def scale(values: Sequence[float], blend: float, extent: int) -> Callable[[float], float]:
    """Return the map's own scale along one axis, for any value and not only an entry's.

    An entry is drawn part of the way from its true place toward its rank among
    the entries. Between two entries the rank is read off the straight line
    between them, so the scale never turns back on itself.
    """
    ordered = sorted(values)
    low, high, last = ordered[0], ordered[-1], len(ordered) - 1

    def rank(value: float) -> float:
        if value <= low:
            return 0.0
        if value >= high:
            return 1.0
        above = bisect.bisect_right(ordered, value)
        before, after = ordered[above - 1], ordered[above]
        return (above - 1 + (value - before) / (after - before)) / last

    def place(value: float) -> float:
        return (blend * rank(value) + (1 - blend) * (value - low) / (high - low)) * extent

    return place


def back(place: Callable[[float], float], wanted: float, low: float, high: float) -> float:
    """Return the value that a rising scale draws at a wanted position, by halving."""
    for _ in range(STEPS):
        middle = (low + high) / 2
        if place(middle) < wanted:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def rings(source: Mapping[str, Any]) -> list[Ring]:
    """Return every ring of every polygon in a GeoJSON file of polygons.

    Raises:
        LandError: the file holds something other than polygons.
    """
    found: list[Ring] = []
    for feature in source.get("features", []):
        geometry = feature["geometry"]
        if geometry["type"] == "Polygon":
            found += geometry["coordinates"]
        elif geometry["type"] == "MultiPolygon":
            found += [ring for polygon in geometry["coordinates"] for ring in polygon]
        else:
            raise LandError(f"the source holds a {geometry['type']}, not a polygon")
    if not found:
        raise LandError("the source holds no polygon")
    return found


def inside(longitude: float, latitude: float, ring: Ring) -> bool:
    """Say whether a point is inside one ring, by counting the edges east of it."""
    found = False
    for (x1, y1), (x2, y2) in itertools.pairwise(ring):
        if (y1 > latitude) != (y2 > latitude) and longitude < x1 + (latitude - y1) * (x2 - x1) / (
            y2 - y1
        ):
            found = not found
    return found


def raster(
    coordinates: Mapping[str, tuple[float, float]],
    source: Mapping[str, Any],
    fine: int = FINE,
) -> Land:
    """Return the backdrop for the map of tiles that these coordinates give."""
    columns, rows, blend = tilemap.COLUMNS, tilemap.ROWS, tilemap.BLEND
    across = [
        longitude + WORLD if longitude < tilemap.SPLIT else longitude
        for _, longitude in coordinates.values()
    ]
    down = [
        miller(max(tilemap.SOUTH, min(tilemap.NORTH, latitude)))
        for latitude, _ in coordinates.values()
    ]
    x = scale(across, blend, columns - 1)
    y = scale(down, blend, rows - 1)
    longitudes = []
    for index in range(columns * fine):
        value = back(x, (index + 0.5) / fine - 0.5, tilemap.SPLIT, tilemap.SPLIT + WORLD)
        longitudes.append(value - WORLD if value > WORLD / 2 else value)
    latitudes = [
        back(lambda latitude: -y(miller(latitude)), -((index + 0.5) / fine - 0.5), -89.0, 89.0)
        for index in range(rows * fine)
    ]
    boxed = [
        (
            min(point[0] for point in ring),
            max(point[0] for point in ring),
            min(point[1] for point in ring),
            max(point[1] for point in ring),
            ring,
        )
        for ring in rings(source)
    ]
    squares = []
    for latitude in latitudes:
        row = []
        for longitude in longitudes:
            hits = sum(
                inside(longitude, latitude, ring)
                for west, east, south, north, ring in boxed
                if west <= longitude <= east and south <= latitude <= north
            )
            row.append(hits % 2 == 1 and abs(latitude) < MOST_LATITUDE)
        squares.append(tuple(row))
    return Land(columns * fine, rows * fine, fine, tuple(squares))


def drawing(land: Land) -> str:
    """Return the backdrop as an SVG image: one small round dot for each square of land.

    The dots are one path of strokes of no length with round ends, which a
    browser draws as discs, so the file stays small.
    """
    moves = []
    for row, squares in enumerate(land.squares):
        last = None
        for column, square in enumerate(squares):
            if not square:
                continue
            if last is None:
                moves.append(f"M{column}.5 {row}.5h0")
            else:
                moves.append(f"m{column - last} 0h0")
            last = column
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {land.columns} {land.rows}">'
        f'<path fill="none" stroke="{DOT}" stroke-width="{DOT_WIDTH}" stroke-linecap="round" '
        f'd="{"".join(moves)}"/></svg>\n'
    )


def write(land: Land, source: str, path: Path) -> None:
    """Write the backdrop as JSON: one line of the file for each row of the grid."""
    lines = ",\n".join(
        f'    "{"".join("#" if square else "." for square in row)}"' for row in land.squares
    )
    head = json.dumps({"source": source, "fine": land.fine}, ensure_ascii=False, indent=2)
    path.write_text(f'{head[:-2]},\n  "rows": [\n{lines}\n  ]\n}}\n', encoding="utf-8")


def read(path: Path) -> Land:
    """Read the backdrop.

    Raises:
        LandError: the file is missing, or its rows are not all of one length.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise LandError(f"{path} cannot be read: {error}") from error
    lines = data.get("rows")
    fine = data.get("fine")
    if not isinstance(lines, list) or not lines or not isinstance(fine, int) or fine < 1:
        raise LandError(f"{path} does not hold a grid of land")
    width = len(lines[0])
    if any(not isinstance(line, str) or len(line) != width for line in lines):
        raise LandError(f"{path} has rows of different lengths")
    if width % fine or len(lines) % fine:
        raise LandError(f"{path} does not divide into whole tiles")
    squares = tuple(tuple(character == "#" for character in line) for line in lines)
    return Land(width, len(lines), fine, squares)
