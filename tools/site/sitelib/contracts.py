"""Hold a data file to its contract.

`tools/site/schemas/` holds copies of the three schemas the site reads, `board/1`,
`cell/1` and `matrix/1`. A file of an export is checked against the copy for the
kind of file it is, so a board is held to `board/1` whatever it says it is.

The folder also holds copies of two schemas of the audits repository: the
summary of an audit, `audit-summary/2`, and one finding of it, `finding/2`.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path

from sitelib import jsonschema, tuples

SCHEMAS = Path(__file__).resolve().parents[1] / "schemas"
"""Where the copies are."""
BOARD, CELL, MATRIX = "board", "cell", "matrix"
NAMES = (BOARD, CELL, MATRIX)
"""The contracts of an export, each by the name of its kind of file."""
AUDIT_SUMMARY, FINDING = "audit-summary", "finding"
"""The contracts of an audit: its summary, and each line of its file of findings."""


def file_of(name: str) -> str:
    """Return the name of a contract's schema file."""
    return f"{name}.schema.json"


@functools.cache
def validator(name: str) -> jsonschema.Validator:
    """Return the validator for one of the contracts, made from the copy of its schema."""
    schema = json.loads((SCHEMAS / file_of(name)).read_text(encoding="utf-8"))
    kind = tuples.Validator if name in (AUDIT_SUMMARY, FINDING) else jsonschema.Validator
    return kind(schema)


def errors(name: str, data: object) -> list[str]:
    """Return what in a value breaks the contract for its kind of file, each as one line."""
    return validator(name).errors(data)
