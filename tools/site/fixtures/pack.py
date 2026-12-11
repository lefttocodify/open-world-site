"""Pack an export folder into the fixture the tests read, or unpack the fixture.

    python3 tools/site/fixtures/pack.py pack EXPORT
    python3 tools/site/fixtures/pack.py unpack OUT

The fixture is `real-export.tar.gz` beside this file: an export written by the
real export of lefttocodify/open-world-laws, at the commit its own files name in
`built_from`. It is packed because the board alone is several megabytes of JSON.
Packing the same folder twice gives the same bytes: the entries are sorted and
carry no time, owner or mode of the machine that packed them.
"""

from __future__ import annotations

import argparse
import gzip
import io
import sys
import tarfile
from collections.abc import Sequence
from pathlib import Path

FIXTURE = Path(__file__).resolve().parent / "real-export.tar.gz"
MODE = 0o644


def pack(folder: Path, fixture: Path = FIXTURE) -> int:
    """Write the fixture from an export folder, and return how many files it holds."""
    paths = sorted(path for path in folder.rglob("*.json") if path.is_file())
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for path in paths:
            data = path.read_bytes()
            entry = tarfile.TarInfo(path.relative_to(folder).as_posix())
            entry.size = len(data)
            entry.mode = MODE
            archive.addfile(entry, io.BytesIO(data))
    with fixture.open("wb") as file, gzip.GzipFile(fileobj=file, mode="wb", mtime=0) as packed:
        packed.write(raw.getvalue())
    return len(paths)


def unpack(out: Path, fixture: Path = FIXTURE) -> Path:
    """Unpack the fixture into a folder, and return the folder."""
    out.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fixture, mode="r:gz") as archive:
        archive.extractall(out, filter="data")
    return out


def main(argv: Sequence[str] | None = None) -> int:
    """Pack or unpack, and say what was done."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("action", choices=("pack", "unpack"))
    parser.add_argument("folder", type=Path, help="the export folder to read or to write")
    arguments = parser.parse_args(argv)
    if arguments.action == "pack":
        print(f"{pack(arguments.folder)} files packed into {FIXTURE}")
    else:
        print(f"the fixture unpacked into {unpack(arguments.folder)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
