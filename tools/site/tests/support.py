"""What the site's tests share: the two exports and the two built sites, each made once."""

from __future__ import annotations

import atexit
import functools
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fixtures"))

import demo
import pack
from sitelib import build, export, join, tilemap
from sitelib.shell import Site

TOOLS = Path(__file__).resolve().parents[1]
ROOT = TOOLS.parents[1]
SOURCE = ROOT / "site"
SCHEMAS = TOOLS / "schemas"
AUDITS = TOOLS / "fixtures" / "audits"
BASE_URL = "https://site.example"
PLACES = 12
"""How many places the tests' made-up export gives cells: enough for every kind of page."""
COMMIT = "0f1e2d3c4b" * 4
"""A made-up commit of this repository, which the tests' real site says it was built from."""


@functools.cache
def scratch() -> Path:
    folder = Path(tempfile.mkdtemp(prefix="owl-site-tests-"))
    atexit.register(shutil.rmtree, folder, ignore_errors=True)
    return folder


@functools.cache
def real_export() -> Path:
    return pack.unpack(scratch() / "real-export")


@functools.cache
def demo_export() -> Path:
    out = scratch() / "demo-export"
    demo.write(real_export(), out, places=PLACES)
    return out


@functools.cache
def real_site() -> Path:
    out = scratch() / "real-site"
    build.build(real_export(), SOURCE, out, BASE_URL, commit=COMMIT, audits=AUDITS)
    return out


@functools.cache
def real_site_with(joining: str) -> Path:
    """Return the site built from the real export in a state of joining that is named."""
    out = scratch() / f"real-site-{joining}"
    build.build(real_export(), SOURCE, out, BASE_URL, joining, audits=AUDITS)
    return out


@functools.cache
def demo_site() -> Path:
    out = scratch() / "demo-site"
    build.build(demo_export(), SOURCE, out, BASE_URL)
    return out


def site(made_up: bool) -> Site:
    """Return what a build makes its pages from, for the real data or the made-up data."""
    return Site(
        export=export.load(demo_export() if made_up else real_export()),
        tiles=tilemap.read(SOURCE / "map" / "tiles.json"),
        templates=build.read_templates(SOURCE / "templates"),
        version="test",
        fonts="test",
        base_url=BASE_URL,
        join=join.read(SOURCE / "join"),
        joining=join.OPEN if made_up else join.CLOSED,
    )


def page(built: Path, path: str) -> str:
    """Return the page of a built site at a path such as `about`."""
    return (built / path / "index.html").read_text(encoding="utf-8")


def assets(built: Path) -> Path:
    """Return the one folder of a built site that holds its styles and scripts."""
    (folder,) = (built / "assets").iterdir()
    return folder


def data_files(folder: Path) -> list[Path]:
    return sorted(folder.rglob("*.json"))


def read(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data
