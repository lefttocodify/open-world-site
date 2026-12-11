"""Lay the registry's ISO 3166-1 entries out as a tile map: one tile each, on a grid.

A tile map draws no borders, so it takes no position on any disputed one, and a
small country is as visible as a large one. The layout is computed, not drawn by
hand: each entry starts from one coordinate (Wikidata's coordinate location of its
item, public domain), and the entries are assigned to grid squares so that the sum
of the squared distances they move is the least possible. `site/map/tiles.json`
holds the result, and `tools/site/make_tiles.py` writes it again.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

COLUMNS = 38
ROWS = 20
BLEND = 0.15
"""How far each entry moves from its place on the map toward its rank among the
others, on each axis. More spreads the crowded regions and loses the oceans."""
SPLIT = -125.0
"""Entries west of this longitude are drawn at the east end, so that the Pacific
islands stay together."""
NORTH = 75.0
SOUTH = -60.0


class TileError(Exception):
    """The tile map and the entries asked of it disagree."""


@dataclass(frozen=True)
class Tiles:
    """A tile map: the size of the grid, and each entry's column and row, from 0."""

    columns: int
    rows: int
    places: Mapping[str, tuple[int, int]]

    def place(self, jurisdiction: str) -> tuple[int, int]:
        """Return an entry's column and row.

        Raises:
            TileError: the entry has no tile.
        """
        if jurisdiction not in self.places:
            raise TileError(
                f"{jurisdiction} has no tile: add its coordinate to site/map/coordinates.json "
                "and run tools/site/make_tiles.py"
            )
        return self.places[jurisdiction]


def assign(cost: Sequence[Sequence[float]]) -> list[int]:  # noqa: PLR0912  (the assignment method, kept whole)
    """Return, for each row of a cost table, a column of its own, at the least total cost.

    The table has at least as many columns as rows. This is the Hungarian method
    with potentials, which takes time in rows squared times columns.
    """
    rows, columns = len(cost), len(cost[0])
    row_potential = [0.0] * (rows + 1)
    column_potential = [0.0] * (columns + 1)
    taken_by = [0] * (columns + 1)
    came_from = [0] * (columns + 1)
    for row in range(1, rows + 1):
        taken_by[0] = row
        column = 0
        least = [math.inf] * (columns + 1)
        used = [False] * (columns + 1)
        while True:
            used[column] = True
            current = taken_by[column]
            delta = math.inf
            following = 0
            for other in range(1, columns + 1):
                if used[other]:
                    continue
                reduced = (
                    cost[current - 1][other - 1] - row_potential[current] - column_potential[other]
                )
                if reduced < least[other]:
                    least[other] = reduced
                    came_from[other] = column
                if least[other] < delta:
                    delta = least[other]
                    following = other
            for other in range(columns + 1):
                if used[other]:
                    row_potential[taken_by[other]] += delta
                    column_potential[other] -= delta
                else:
                    least[other] -= delta
            column = following
            if taken_by[column] == 0:
                break
        while column != 0:
            previous = came_from[column]
            taken_by[column] = taken_by[previous]
            column = previous
    result = [0] * rows
    for column in range(1, columns + 1):
        if taken_by[column] != 0:
            result[taken_by[column] - 1] = column - 1
    return result


def _spread(values: Mapping[str, float], blend: float, extent: int) -> dict[str, float]:
    """Scale values to 0..extent, moved part of the way toward their rank among the others."""
    low, high = min(values.values()), max(values.values())
    order = sorted(values, key=lambda key: (values[key], key))
    rank = {key: index / (len(order) - 1) for index, key in enumerate(order)}
    return {
        key: (blend * rank[key] + (1 - blend) * (value - low) / (high - low)) * extent
        for key, value in values.items()
    }


def layout(
    coordinates: Mapping[str, tuple[float, float]],
    columns: int = COLUMNS,
    rows: int = ROWS,
    blend: float = BLEND,
) -> Tiles:
    """Assign each entry, given as latitude and longitude, a square of its own on the grid.

    Latitudes are drawn on Miller's cylindrical projection, which gives the middle
    latitudes, where most entries are, more room than a plain grid of degrees.
    """
    across: dict[str, float] = {}
    down: dict[str, float] = {}
    for key, (latitude, longitude) in coordinates.items():
        across[key] = longitude + 360 if longitude < SPLIT else longitude
        bounded = max(SOUTH, min(NORTH, latitude))
        down[key] = -1.25 * math.log(math.tan(math.pi / 4 + 0.4 * math.radians(bounded)))
    x = _spread(across, blend, columns - 1)
    y = _spread(down, blend, rows - 1)
    keys = sorted(coordinates)
    squares = [(column, row) for row in range(rows) for column in range(columns)]
    cost = [
        [(x[key] - column) ** 2 + (y[key] - row) ** 2 for column, row in squares] for key in keys
    ]
    chosen = assign(cost)
    return Tiles(columns, rows, {key: squares[chosen[index]] for index, key in enumerate(keys)})


def read_coordinates(path: Path) -> dict[str, tuple[float, float]]:
    """Read the coordinates file: each entry's latitude and longitude."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        key: (float(entry["latitude"]), float(entry["longitude"]))
        for key, entry in data["entries"].items()
    }


def write(tiles: Tiles, path: Path) -> None:
    """Write a tile map as JSON, with one entry on each line, in order."""
    entries = ",\n".join(
        f"    {json.dumps(key)}: [{column}, {row}]"
        for key, (column, row) in sorted(tiles.places.items())
    )
    text = (
        f'{{\n  "columns": {tiles.columns},\n  "rows": {tiles.rows},\n'
        f'  "tiles": {{\n{entries}\n  }}\n}}\n'
    )
    path.write_text(text, encoding="utf-8")


def read(path: Path) -> Tiles:
    """Read a tile map.

    Raises:
        TileError: two entries share a square, or one is outside the grid.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    places = {key: (int(place[0]), int(place[1])) for key, place in data["tiles"].items()}
    tiles = Tiles(int(data["columns"]), int(data["rows"]), places)
    if len(set(places.values())) != len(places):
        raise TileError(f"{path}: two entries share a square")
    for key, (column, row) in places.items():
        if not (0 <= column < tiles.columns and 0 <= row < tiles.rows):
            raise TileError(f"{path}: {key} is outside the grid")
    return tiles
