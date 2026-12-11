"""Read a topic's answers one part at a time, so that each part can be drawn and sorted.

An answer is often a structure of several parts, such as the voting age for each
chamber. A facet is one such part, found by walking the answer's shape. A reading
is what one jurisdiction's answer says for one facet: a quantity, a choice, some
other value, or one of the four kinds of no-answer.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from sitelib import values
from sitelib.values import Context, Measure, Shape

DEPTH = 3
"""How many structures deep the facets go. Below that, a part is shown as text."""


@dataclass(frozen=True)
class Facet:
    """One part of a topic's answer: the path of fields that leads to it, and its shape."""

    path: tuple[str, ...]
    shape: Shape
    description: str

    @property
    def key(self) -> str:
        """Return the facet's key: its path, joined with dots."""
        return ".".join(self.path) or "answer"

    @property
    def label(self) -> str:
        """Return the facet's name in words."""
        return " · ".join(values.label(part) for part in self.path) or "Answer"


@dataclass(frozen=True)
class Reading:
    """What one answer says for one facet."""

    kind: str
    """`value` when the answer gives the facet a value, or the kind of no-answer."""
    text: str
    measure: Measure | None = None
    choice: str | None = None
    value: Any = None
    """The value itself, with its shape, where the answer gives one."""
    shape: Shape | None = None


def unwrap(shape: Shape) -> Shape:
    """Return the shape of the value inside any outcomes and options around it."""
    while shape["type"] in ("outcome", "option"):
        shape = shape["item"]
    return shape


def _walk(shape: Shape, path: tuple[str, ...], description: str) -> Iterator[Facet]:
    inner = unwrap(shape)
    if inner["type"] == "structure" and not values.is_age(inner) and len(path) < DEPTH:
        for field in inner["fields"]:
            yield from _walk(field["shape"], (*path, field["key"]), field["description"])
    else:
        yield Facet(path, shape, description)


def facets(answer_type: Shape) -> list[Facet]:
    """Return the facets of an answer's shape, in the order of its fields."""
    if answer_type["type"] == "narrowed":
        return [
            Facet(("headline",), {"type": "outcome", "item": answer_type["headline"]}, ""),
            Facet(("effective",), {"type": "outcome", "item": answer_type["effective"]}, ""),
        ]
    return list(_walk(answer_type, (), ""))


def _no_answer(outcome: Mapping[str, Any]) -> Reading:
    return Reading(str(outcome["case"]), values.OUTCOME_WORDS[str(outcome["case"])])


def _settle(value: Any, shape: Shape, context: Context) -> Reading:  # noqa: ANN401
    """Read a value at the end of a facet's path, through any outcome or option around it."""
    while shape["type"] in ("outcome", "option"):
        if shape["type"] == "outcome":
            if value["case"] != "determined":
                return _no_answer(value)
            value = value["value"]
        elif value is None:
            return Reading("value", "None", choice="None")
        shape = shape["item"]
    return Reading(
        "value",
        values.text(value, shape, context),
        values.measure(value, shape, context),
        values.choice(value, shape),
        value,
        shape,
    )


def read(outcome: Mapping[str, Any], answer_type: Shape, facet: Facet, context: Context) -> Reading:
    """Return what an answer, given as its outcome, says for a facet."""
    if outcome["case"] != "determined":
        return _no_answer(outcome)
    value: Any = outcome["value"]
    shape = answer_type
    if answer_type["type"] == "narrowed":
        return _settle(value[facet.path[0]], facet.shape, context)
    for key in facet.path:
        while shape["type"] in ("outcome", "option"):
            if shape["type"] == "outcome":
                if value["case"] != "determined":
                    return _no_answer(value)
                value = value["value"]
            elif value is None:
                return Reading("value", "None", choice="None")
            shape = shape["item"]
        field = next(f for f in shape["fields"] if f["key"] == key)
        value, shape = value[key], field["shape"]
    return _settle(value, shape, context)


def choices(facet: Facet, readings: Sequence[Reading]) -> list[str]:
    """Return the choices a facet's readings make, in the order the shape declares them.

    A choice the shape does not declare, such as None, comes after the others.
    """
    inner = unwrap(facet.shape)
    declared: list[str] = []
    if inner["type"] == "boolean":
        declared = ["Yes", "No"]
    elif inner["type"] == "enumeration":
        declared = [values.label(item["value"]) for item in inner["values"]]
    elif inner["type"] == "variant":
        declared = [values.label(item["case"]) for item in inner["cases"]]
    made = [reading.choice for reading in readings if reading.choice is not None]
    return [name for name in declared if name in made] + sorted(set(made) - set(declared))
