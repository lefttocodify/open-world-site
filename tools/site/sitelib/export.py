"""Read a folder of exported data files, as the contracts board/1, cell/1 and matrix/1 fix them.

The site reads the export as files and nothing else. A value read from a file is
kept as the JSON gave it: the pages show the export's numbers and never compute a
count of their own.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BOARD = "board.json"
MERGED_STATES = frozenset({"merged", "L1", "L2", "L3"})

Json = dict[str, Any]


class ExportError(Exception):
    """The export folder does not hold what the contracts say it holds."""


@dataclass(frozen=True)
class Export:
    """One export: the board, every cell file and every matrix file."""

    folder: Path
    board: Json
    cells: dict[str, Json]
    """Each cell file, by cell id."""
    matrices: dict[tuple[str, int], Json]
    """Each matrix file, by topic id and topic version."""

    @property
    def fixture(self) -> str | None:
        """Return what a made-up export says about itself, or None for a real one."""
        value = self.board.get("fixture")
        return value if isinstance(value, str) else None

    def jurisdiction(self, jurisdiction_id: str) -> Json:
        """Return the board's entry for a jurisdiction.

        Raises:
            ExportError: the board does not list it.
        """
        for entry in self.board["jurisdictions"]:
            if entry["jurisdiction"] == jurisdiction_id:
                return dict(entry)
        raise ExportError(f"the board does not list the jurisdiction {jurisdiction_id}")

    def topic(self, topic_id: str) -> Json:
        """Return the board's entry for a topic.

        Raises:
            ExportError: the board does not list it.
        """
        for entry in self.board["topics"]:
            if entry["topic"] == topic_id:
                return dict(entry)
        raise ExportError(f"the board does not list the topic {topic_id}")


def read_json(path: Path) -> Json:
    """Read one data file.

    Raises:
        ExportError: the file is missing or does not hold one JSON object.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ExportError(f"{path} cannot be read as JSON: {error}") from error
    if not isinstance(data, dict):
        raise ExportError(f"{path} does not hold one JSON object")
    return data


def cell_path(cell_id: str) -> str:
    """Return the path of a cell's file in the export, from its id."""
    jurisdiction, _, topic = cell_id.partition(":")
    return f"cells/{jurisdiction}/{topic}.json"


def matrix_path(topic: str, version: int) -> str:
    """Return the path of a matrix file in the export."""
    return f"matrix/{topic}/{version}.json"


def load(folder: Path) -> Export:
    """Read an export folder.

    Raises:
        ExportError: a file is missing, unreadable, or disagrees with the board:
            a merged cell on the board without a file, or a file without one.
    """
    board = read_json(folder / BOARD)
    if board.get("schema") != "board/1":
        raise ExportError(f"{folder / BOARD} is not a board/1 file")
    cells: dict[str, Json] = {}
    for path in sorted((folder / "cells").rglob("*.json")):
        data = read_json(path)
        if cell_path(str(data.get("cell"))) != path.relative_to(folder).as_posix():
            raise ExportError(f"{path} holds {data.get('cell')}, not the cell its path names")
        cells[data["cell"]] = data
    matrices: dict[tuple[str, int], Json] = {}
    for path in sorted((folder / "matrix").rglob("*.json")):
        data = read_json(path)
        key = (str(data.get("topic")), int(data.get("topic_version", 0)))
        if matrix_path(*key) != path.relative_to(folder).as_posix():
            raise ExportError(f"{path} holds another topic or version than its path names")
        matrices[key] = data
    merged = {
        cell["cell"]
        for entry in board["jurisdictions"]
        for cell in entry["cells"]
        if cell["state"] in MERGED_STATES
    }
    if merged != set(cells):
        odd = sorted(merged ^ set(cells))[:5]
        raise ExportError(f"the board and the cell files disagree about merged cells: {odd}")
    return Export(folder, board, cells, matrices)
