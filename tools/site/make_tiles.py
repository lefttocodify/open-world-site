"""Write the tile map again from the coordinates.

    python3 tools/site/make_tiles.py

It reads `site/map/coordinates.json` and writes `site/map/tiles.json`. Run it
after adding an entry to the coordinates, and commit both files together.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sitelib import tilemap

MAP = Path(__file__).resolve().parents[2] / "site" / "map"


def main() -> int:
    """Compute the layout and write it."""
    coordinates = tilemap.read_coordinates(MAP / "coordinates.json")
    tiles = tilemap.layout(coordinates)
    tilemap.write(tiles, MAP / "tiles.json")
    print(f"{len(tiles.places)} tiles on a grid of {tiles.columns} by {tiles.rows}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
