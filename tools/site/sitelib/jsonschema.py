"""Validate values against the subset of JSON Schema (draft 2020-12) the contracts use.

The tools use the standard library only, so they carry this small validator instead
of a full one. It knows the keywords in KEYWORDS and refuses a schema that uses any
other, so a schema can never ask for a rule that is silently skipped.

This file is a copy of `tools/owllib/jsonschema.py` of lefttocodify/open-world-laws,
at the commit that `tools/site/schemas/README.md` names. Change it there first.
"""

from __future__ import annotations

import datetime
import functools
import json
import re
import urllib.parse
from collections.abc import Mapping
from pathlib import Path

ANNOTATIONS = frozenset(
    {"$schema", "$id", "$comment", "$defs", "title", "description", "examples", "default"}
)
KEYWORDS = frozenset(
    {
        "type",
        "enum",
        "const",
        "pattern",
        "format",
        "minLength",
        "maxLength",
        "minimum",
        "maximum",
        "properties",
        "required",
        "additionalProperties",
        "propertyNames",
        "items",
        "minItems",
        "maxItems",
        "uniqueItems",
        "contains",
        "minContains",
        "maxContains",
        "$ref",
        "allOf",
        "anyOf",
        "oneOf",
        "if",
        "then",
        "else",
    }
)
TYPES = frozenset({"string", "integer", "number", "boolean", "null", "object", "array"})
FORMATS = frozenset({"date", "date-time", "uri"})
# Shorthand classes differ between ECMA-262 and Python, so patterns spell classes out.
SHORTHANDS = re.compile(r"\\[dDwWsSbB]")
DATE_TIME_RE = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:[Zz]|[+-][0-9]{2}:[0-9]{2})"
)


class SchemaError(ValueError):
    """A schema that this validator cannot apply faithfully."""


def load(path: Path) -> dict[str, object]:
    """Read a schema file.

    Raises:
        SchemaError: the file does not hold a JSON object.
    """
    schema = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(schema, dict):
        raise SchemaError(f"{path} does not hold a JSON object")
    return schema


@functools.cache
def _compile(pattern: str) -> re.Pattern[str]:
    r"""Compile an ECMA-262 pattern for Python.

    Outside a character class, "$" means the end of the input in ECMA-262 but also
    matches before a final line feed in Python, so it becomes "\\Z".
    """
    if SHORTHANDS.search(pattern):
        raise SchemaError(f"pattern {pattern!r} uses a shorthand class; spell the class out")
    out: list[str] = []
    in_class = False
    escaped = False
    for character in pattern:
        if escaped:
            escaped = False
        elif character == "\\":
            escaped = True
        elif character == "[":
            in_class = True
        elif character == "]":
            in_class = False
        elif character == "$" and not in_class:
            out.append(r"\Z")
            continue
        out.append(character)
    return re.compile("".join(out))


def _type_of(value: object) -> str:
    """Return the JSON type of a Python value."""
    if value is None:
        return "null"
    names: list[tuple[type, str]] = [
        (bool, "boolean"),
        (int, "integer"),
        (float, "number"),
        (str, "string"),
        (dict, "object"),
        (list, "array"),
    ]
    for kind, name in names:
        if isinstance(value, kind):
            return name
    return type(value).__name__


def _equal(left: object, right: object) -> bool:
    """Compare two JSON values the way JSON Schema does: true is not 1."""
    left_type, right_type = _type_of(left), _type_of(right)
    numbers = {"integer", "number"}
    if left_type in numbers and right_type in numbers:
        return left == right
    if left_type != right_type:
        return False
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(map(_equal, left, right))
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(_equal(left[k], right[k]) for k in left)
    return left == right


def _has_type(value: object, wanted: str) -> bool:
    """Say whether a value is of a JSON Schema type."""
    actual = _type_of(value)
    return actual == wanted or (wanted == "number" and actual == "integer")


def _format_holds(name: str, value: str) -> bool:
    """Say whether a string is a valid instance of a format."""
    if name == "date":
        try:
            datetime.date.fromisoformat(value)
        except ValueError:
            return False
        return len(value) == len("YYYY-MM-DD")
    if name == "date-time":
        if DATE_TIME_RE.fullmatch(value) is None:
            return False
        try:
            datetime.datetime.fromisoformat(value.upper().replace("Z", "+00:00"))
        except ValueError:
            return False
        return True
    parsed = urllib.parse.urlsplit(value)
    return bool(parsed.scheme) and value.isprintable() and " " not in value


class Validator:
    """Validates values against one schema and the definitions inside it."""

    def __init__(self, schema: Mapping[str, object]) -> None:
        """Keep the schema, checking that it uses only supported keywords.

        Raises:
            SchemaError: the schema uses a keyword this validator does not know.
        """
        self.root = schema
        self._check_keywords(schema, "#")

    def _check_keywords(self, schema: object, where: str) -> None:
        if not isinstance(schema, Mapping):
            raise SchemaError(f"{where}: a schema must be an object")
        for key, value in schema.items():
            if key not in KEYWORDS and key not in ANNOTATIONS:
                raise SchemaError(f"{where}: keyword '{key}' is not supported")
            for name, sub in _subschemas(key, value, where):
                self._check_keywords(sub, f"{where}/{key}/{name}")
            if (
                key == "additionalProperties"
                and value is not False
                and not isinstance(value, Mapping)
            ):
                raise SchemaError(f"{where}: additionalProperties is false or a schema")
            if key == "pattern":
                try:
                    _compile(str(value))
                except re.error as error:
                    raise SchemaError(f"{where}: pattern does not compile: {error}") from error
            if key == "format" and value not in FORMATS:
                raise SchemaError(f"{where}: format '{value}' is not supported")
            if key == "type":
                _type_names(value)

    def errors(self, value: object) -> list[str]:
        """Return every way the value breaks the schema, as 'where: what' lines."""
        return self._errors(value, self.root, "")

    def _resolve(self, reference: object) -> Mapping[str, object]:
        if not isinstance(reference, str) or not reference.startswith("#/$defs/"):
            raise SchemaError(f"only local references to #/$defs/ are supported: {reference!r}")
        definitions = self.root.get("$defs")
        target = (
            definitions.get(reference.removeprefix("#/$defs/"))
            if isinstance(definitions, Mapping)
            else None
        )
        if not isinstance(target, Mapping):
            raise SchemaError(f"reference {reference} names no definition")
        return target

    def _errors(self, value: object, schema: Mapping[str, object], where: str) -> list[str]:
        label = where or "the value"
        found: list[str] = []
        if "$ref" in schema:
            found += self._errors(value, self._resolve(schema["$ref"]), where)
        found += self._type_errors(value, schema, label)
        if found:
            return found
        found += self._value_errors(value, schema, label)
        if isinstance(value, dict):
            found += self._object_errors(value, schema, where)
        if isinstance(value, list):
            found += self._array_errors(value, schema, where, label)
        found += self._combined_errors(value, schema, where, label)
        return found

    def _type_errors(self, value: object, schema: Mapping[str, object], label: str) -> list[str]:
        names = _type_names(schema.get("type"))
        if not names or any(_has_type(value, name) for name in names):
            return []
        if names == ["null"]:
            return [f"{label}: must be empty"]
        if value is None:
            return [f"{label}: must not be empty"]
        return [f"{label}: must be {' or '.join(names)}, not {_type_of(value)}"]

    def _value_errors(self, value: object, schema: Mapping[str, object], label: str) -> list[str]:
        found: list[str] = []
        if "const" in schema and not _equal(value, schema["const"]):
            found.append(f"{label}: must be {json.dumps(schema['const'])}")
        choices = schema.get("enum")
        if isinstance(choices, list) and not any(_equal(value, choice) for choice in choices):
            shown = ", ".join(json.dumps(choice) for choice in choices)
            found.append(f"{label}: {json.dumps(value)} is not one of {shown}")
        if isinstance(value, str):
            found += self._string_errors(value, schema, label)
        if isinstance(value, int | float) and not isinstance(value, bool):
            low, high = schema.get("minimum"), schema.get("maximum")
            if isinstance(low, int | float) and value < low:
                found.append(f"{label}: must be at least {low}")
            if isinstance(high, int | float) and value > high:
                found.append(f"{label}: must be at most {high}")
        return found

    def _string_errors(self, value: str, schema: Mapping[str, object], label: str) -> list[str]:
        found: list[str] = []
        pattern = schema.get("pattern")
        if isinstance(pattern, str) and _compile(pattern).search(value) is None:
            found.append(f"{label}: {json.dumps(value, ensure_ascii=False)} is not well formed")
        shortest = schema.get("minLength")
        if isinstance(shortest, int) and len(value) < shortest:
            found.append(f"{label}: shorter than {shortest} characters")
        longest = schema.get("maxLength")
        if isinstance(longest, int) and len(value) > longest:
            found.append(f"{label}: longer than {longest} characters")
        form = schema.get("format")
        if isinstance(form, str) and not _format_holds(form, value):
            found.append(f"{label}: {json.dumps(value, ensure_ascii=False)} is not a valid {form}")
        return found

    def _object_errors(
        self, value: dict[str, object], schema: Mapping[str, object], where: str
    ) -> list[str]:
        found: list[str] = []
        prefix = f"{where}." if where else ""
        properties = schema.get("properties")
        known: Mapping[str, object] = properties if isinstance(properties, Mapping) else {}
        required = schema.get("required")
        if isinstance(required, list):
            found += [f"{prefix}{name}: is missing" for name in required if name not in value]
        additional = schema.get("additionalProperties")
        if additional is False:
            found += [
                f"{prefix}{name}: is not a known field" for name in value if name not in known
            ]
        elif isinstance(additional, Mapping):
            for name, item in value.items():
                if name not in known:
                    found += self._errors(item, additional, f"{prefix}{name}")
        names = schema.get("propertyNames")
        if isinstance(names, Mapping):
            for name in value:
                found += self._errors(name, names, f"{prefix}{name} (the name)")
        for name, sub in known.items():
            if name in value and isinstance(sub, Mapping):
                found += self._errors(value[name], sub, f"{prefix}{name}")
        return found

    def _array_errors(
        self, value: list[object], schema: Mapping[str, object], where: str, label: str
    ) -> list[str]:
        found: list[str] = []
        fewest = schema.get("minItems")
        if isinstance(fewest, int) and len(value) < fewest:
            found.append(f"{label}: must have at least {fewest} items")
        most = schema.get("maxItems")
        if isinstance(most, int) and len(value) > most:
            found.append(f"{label}: must have at most {most} items")
        if schema.get("uniqueItems") is True and any(
            _equal(item, other) for index, item in enumerate(value) for other in value[:index]
        ):
            found.append(f"{label}: holds the same item twice")
        wanted = schema.get("contains")
        if isinstance(wanted, Mapping):
            held = sum(not self._errors(item, wanted, "") for item in value)
            low, high = schema.get("minContains", 1), schema.get("maxContains")
            if isinstance(low, int) and held < low:
                found.append(f"{label}: must hold at least {low} items of one form, not {held}")
            if isinstance(high, int) and held > high:
                found.append(f"{label}: must hold at most {high} items of one form, not {held}")
        items = schema.get("items")
        if isinstance(items, Mapping):
            for index, item in enumerate(value):
                found += self._errors(item, items, f"{where}[{index}]")
        return found

    def _combined_errors(
        self, value: object, schema: Mapping[str, object], where: str, label: str
    ) -> list[str]:
        found: list[str] = []
        for sub in _schemas(schema.get("allOf")):
            found += self._errors(value, sub, where)
        options = _schemas(schema.get("anyOf"))
        if options and all(self._errors(value, sub, where) for sub in options):
            found.append(f"{label}: matches none of the allowed forms")
        exclusive = _schemas(schema.get("oneOf"))
        if exclusive:
            matching = sum(not self._errors(value, sub, where) for sub in exclusive)
            if matching != 1:
                found.append(f"{label}: matches {matching} of the forms, not exactly one")
        condition = schema.get("if")
        if isinstance(condition, Mapping):
            branch = "then" if not self._errors(value, condition, where) else "else"
            chosen = schema.get(branch)
            if isinstance(chosen, Mapping):
                found += self._errors(value, chosen, where)
        return found


def _subschemas(key: str, value: object, where: str) -> list[tuple[str, object]]:
    """Return the schemas nested under one keyword, each with a name for messages.

    Raises:
        SchemaError: the keyword's value does not have the shape it needs.
    """
    if key in ("properties", "$defs"):
        if not isinstance(value, Mapping):
            raise SchemaError(f"{where}/{key}: must be an object")
        return [(str(name), sub) for name, sub in value.items()]
    if key in ("items", "contains", "if", "then", "else", "propertyNames"):
        return [("", value)]
    if key == "additionalProperties" and isinstance(value, Mapping):
        return [("", value)]
    if key in ("allOf", "anyOf", "oneOf"):
        if not isinstance(value, list):
            raise SchemaError(f"{where}/{key}: must be an array")
        return [(str(index), sub) for index, sub in enumerate(value)]
    return []


def _type_names(value: object) -> list[str]:
    """Return the type names a schema's type keyword allows.

    Raises:
        SchemaError: the keyword names a type JSON Schema does not have.
    """
    if value is None:
        return []
    names = [value] if isinstance(value, str) else value
    if not isinstance(names, list) or not all(name in TYPES for name in names):
        raise SchemaError(f"'type' must name JSON Schema types, not {value!r}")
    return [str(name) for name in names]


def _schemas(value: object) -> list[Mapping[str, object]]:
    """Return the subschemas of an allOf, anyOf or oneOf, or none."""
    if not isinstance(value, list):
        return []
    return [sub for sub in value if isinstance(sub, Mapping)]
