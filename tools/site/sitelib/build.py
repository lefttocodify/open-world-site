"""Build the site: read an export folder and the files in `site/`, and write static pages.

The built folder holds the pages, the styles and scripts, the fonts, the brand
files, and a copy of the export under `data/`, so that every view can link to the
data behind it. Nothing in it is fetched from anywhere else when a page loads.

The styles, the scripts and the land are written under `assets/<version>/`, and
the fonts under `fonts/<version>/`, where each version is a hash of what the
folder holds. A file under such a folder never changes, so a browser may keep
it for as long as it likes: a build with other content has another address.

A build that is told the commit of this repository it runs on writes it to
`built.json` at the root. The deploy builds so, and a later run reads the file
from the live site to see whether the site is behind this repository. The file
also names the release of each audit the site was built from.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

from sitelib import checking as checks
from sitelib import export as exports
from sitelib import headers, health, landmap, shell, summaries, tilemap
from sitelib import join as joins
from sitelib.pages import (
    about,
    cell,
    compare,
    home,
    join,
    jurisdiction,
    leaderboard,
    missing,
)

STYLES = ("tokens.css", "base.css", "dots.css", "home.css", "pages.css", "more.css", "health.css")
"""The style sheets, in the order they are joined into one file."""
VERSION_LENGTH = 10
FONTS_FROM_STYLES = 'url("../fonts/'
"""How a style sheet in `site/assets/css/` names a font, beside it in `site/fonts/`."""
BUILT = "built.json"
"""The file that names the commit and the audits a site was built from."""
COMMIT = re.compile(r"[0-9a-f]{40}")


class BuildError(Exception):
    """The site could not be built."""


@dataclass(frozen=True)
class Built:
    """What a build wrote."""

    pages: int
    files: int
    joining: str
    """The state of joining the site was built in."""
    checking: str
    """Whether the site says that findings can be checked."""
    warnings: tuple[summaries.Warned, ...] = ()
    """Why each summary that was left out was left out."""


def read_templates(folder: Path) -> dict[str, str]:
    """Read every template, by its file name without `.html`."""
    return {path.stem: path.read_text(encoding="utf-8") for path in sorted(folder.glob("*.html"))}


def joined_styles(folder: Path, fonts: str) -> str:
    """Return the style sheets joined into one, in order, naming each font in its folder.

    The joined sheet is served two folders below the root, at
    `assets/<version>/site.css`, and the fonts at `fonts/<fonts>/`.
    """
    joined = "\n".join((folder / name).read_text(encoding="utf-8") for name in STYLES)
    return joined.replace(FONTS_FROM_STYLES, f'url("../../fonts/{fonts}/')


def version_of(*folders: Path) -> str:
    """Return a short hash of every file in the folders, by its name and its content."""
    digest = hashlib.sha256()
    for folder in folders:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                digest.update(path.relative_to(folder.parent).as_posix().encode())
                digest.update(path.read_bytes())
    return digest.hexdigest()[:VERSION_LENGTH]


def pages(site: shell.Site) -> Iterator[shell.Page]:
    """Yield every page of the site."""
    yield home.page(site)
    yield from jurisdiction.pages(site)
    yield from compare.pages(site)
    yield from cell.pages(site)
    yield join.page(site)
    yield leaderboard.page(site)
    yield about.page(site)
    yield missing.page(site)


def copy_tree(source: Path, into: Path) -> int:
    """Copy the files of a folder, and return how many were copied."""
    count = 0
    for path in sorted(source.rglob("*")):
        if path.is_file():
            target = into / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            count += 1
    return count


def joining_for(export: exports.Export, joining: str | None) -> str:
    """Return the state of joining a site is built in.

    Unless one is given, joining is closed. A site built from made-up data is for
    design work and reaches no visitor, so it shows the open state instead.

    Raises:
        BuildError: the state given is not one of the three.
    """
    if joining is None:
        return joins.CLOSED if export.fixture is None else joins.OPEN
    if joining not in joins.JOINING:
        raise BuildError(f"joining is {joining!r}, and must be one of {', '.join(joins.JOINING)}")
    return joining


def built_from(commit: str, audits: Mapping[str, health.Audit]) -> str:
    """Return what `built.json` holds for a site built from a commit and these audits.

    Raises:
        BuildError: it is not the 40 hexadecimal digits of a commit.
    """
    if not COMMIT.fullmatch(commit):
        raise BuildError(f"{commit!r} is not the 40 hexadecimal digits of a commit")
    return json.dumps({"commit": commit, "audits": health.tags(audits)}) + "\n"


def audits_for(export: exports.Export, folder: Path | None) -> dict[str, health.Audit]:
    """Return the audits in a folder, each of a place that has a page and is not invented.

    Raises:
        BuildError: an audit is of a place that the board does not list, that is
            invented, or that has no law of its own.
    """
    audits = health.load(folder) if folder is not None else {}
    for place in audits:
        entry = export.jurisdiction(place)
        if entry["invented"] or not entry["own_law"]:
            raise BuildError(f"there is an audit of {place}, which has no page to show it on")
    return audits


def build(  # noqa: PLR0913, PLR0917  (what to read, where to write, and what the site says)
    data: Path,
    source: Path,
    out: Path,
    base_url: str,
    joining: str | None = None,
    commit: str | None = None,
    audits: Path | None = None,
    checking: str = checks.CLOSED,
) -> Built:
    """Write the site built from the export in `data` and the files in `source` to `out`.

    `joining` is `closed`, `invited` or `open`: see `joining_for` for what a build
    without it shows. `commit` is the commit of this repository the build runs
    on, which is written to `built.json`; without it, no such file is written.
    `audits` is a folder of audits as `fetch_audits.py` writes it; without it, no
    place shows one. `checking` is `closed` or `open`, and says whether a visitor
    can check findings.

    Raises:
        BuildError: `out` holds files already, the export or the tile map cannot
            be used, `joining` or `checking` is not one of its states, or `commit` is
            not a commit's hash, an audit cannot be used, or a summary does not
            have the form of one.
    """
    if out.exists() and any(out.iterdir()):
        raise BuildError(f"{out} is not empty")
    if checking not in checks.CHECKING:
        raise BuildError(
            f"checking is {checking!r}, and must be one of {', '.join(checks.CHECKING)}"
        )
    try:
        export = exports.load(data)
        audited = audits_for(export, audits)
        stamp = built_from(commit, audited) if commit is not None else None
        tiles = tilemap.read(source / "map" / "tiles.json")
        land = landmap.read(source / "map" / "land.json")
        if (land.columns, land.rows) != (tiles.columns * land.fine, tiles.rows * land.fine):
            raise BuildError("land.json is not on the grid of tiles.json: run make_land.py")
        summed, warnings = summaries.load(source / "summaries", export)
        site = shell.Site(
            export=export,
            tiles=tiles,
            templates=read_templates(source / "templates"),
            version=version_of(source / "assets", source / "fonts"),
            fonts=version_of(source / "fonts"),
            base_url=base_url.rstrip("/"),
            join=joins.read(source / "join"),
            joining=joining_for(export, joining),
            audits=audited,
            checking=checking,
            summaries=summed,
        )
        join_text = joins.text(site.join, site.joining)
        written = 0
        for page in pages(site):
            target = out / page.path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(shell.render(site, page), encoding="utf-8")
            written += 1
    except (
        exports.ExportError,
        health.AuditError,
        tilemap.TileError,
        landmap.LandError,
        joins.JoinError,
        summaries.SummaryError,
    ) as error:
        raise BuildError(str(error)) from error
    assets = out / "assets" / site.version
    files = copy_tree(source / "static", out)
    files += copy_tree(source / "fonts", out / "fonts" / site.fonts)
    files += copy_tree(source / "assets" / "js", assets)
    (assets / "site.css").write_text(
        joined_styles(source / "assets" / "css", site.fonts), encoding="utf-8"
    )
    (assets / "land.svg").write_text(landmap.drawing(land), encoding="utf-8")
    (out / "join.txt").write_text(join_text, encoding="utf-8")
    (out / headers.NAME).write_text(headers.text(), encoding="utf-8")
    files += 4 + copy_tree(data, out / "data")
    if stamp is not None:
        (out / BUILT).write_text(stamp, encoding="utf-8")
        files += 1
    return Built(written, written + files, site.joining, site.checking, tuple(warnings))
