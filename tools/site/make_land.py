"""Write the backdrop of the map again from Natural Earth's land polygons.

    python3 tools/site/make_land.py SOURCE

SOURCE is `ne_110m_land.geojson` of Natural Earth, release 5.1.2, which is in the
public domain. The file is not kept in this repository: fetch it from
https://github.com/nvkelso/natural-earth-vector/blob/v5.1.2/geojson/ne_110m_land.geojson
and the command checks that it is the file NOTICE names, by its SHA-256.

It reads `site/map/coordinates.json` too, since the backdrop is drawn in the frame
of the map of tiles, and writes `site/map/land.json`. Run it after
`make_tiles.py` whenever the coordinates change, and commit the files together.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sitelib import landmap, tilemap

MAP = Path(__file__).resolve().parents[2] / "site" / "map"
SHA256 = "9e0729ee253ca7d7a5c4ae9395fb1902264c5377c52e224d13dd85010e2835d9"
SOURCE = (
    "Natural Earth, 1:110m land polygons (ne_110m_land.geojson), release 5.1.2, "
    f"SHA-256 {SHA256}. Natural Earth's data is in the public domain."
)


def main(argv: Sequence[str] | None = None) -> int:
    """Check the source, compute the backdrop and write it."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("source", type=Path, help="ne_110m_land.geojson, release 5.1.2")
    arguments = parser.parse_args(argv)
    try:
        raw = arguments.source.read_bytes()
    except OSError as error:
        print(f"make_land.py: {error}", file=sys.stderr)
        return 1
    found = hashlib.sha256(raw).hexdigest()
    if found != SHA256:
        print(f"make_land.py: the source's SHA-256 is {found}, not {SHA256}", file=sys.stderr)
        return 1
    coordinates = tilemap.read_coordinates(MAP / "coordinates.json")
    try:
        land = landmap.raster(coordinates, json.loads(raw))
    except landmap.LandError as error:
        print(f"make_land.py: {error}", file=sys.stderr)
        return 1
    landmap.write(land, SOURCE, MAP / "land.json")
    print(f"{land.count()} squares of land on a grid of {land.columns} by {land.rows}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
