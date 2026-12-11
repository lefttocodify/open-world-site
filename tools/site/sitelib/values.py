"""Put an exported value into words, by its shape and by no knowledge of its topic.

The export writes every Lean value by one rule and describes it with a shape
(`answer_type`, `local_type`). This module reads the two together, so a new topic
needs no code here. Nothing is interpreted: a value is shown as the data gives it.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
PERCENT = 100
AGE_FIELDS = ("years", "months")
OUTCOME_WORDS = {
    "determined": "Determined",
    "undetermined": "Undetermined",
    "not-applicable": "Not applicable",
    "no-rule": "No written rule",
    "delegated": "Delegated",
}
OUTCOME_GLOSS = {
    "determined": "The text gives the answer.",
    "undetermined": "Something named stands in the way of an answer.",
    "not-applicable": "The text says the institution does not exist here.",
    "no-rule": "A search found no written rule at this tier.",
    "delegated": "The text leaves the rule to another tier or body.",
}
BLOCKER_WORDS = {
    "human": "left to a person",
    "fact": "needs a fact",
    "gap": "not encoded yet",
    "outside": "rests on unwritten law",
}

Shape = Mapping[str, Any]


@dataclass(frozen=True)
class Context:
    """What a value needs besides its shape: how to show each currency."""

    minor_digits: Mapping[str, int]

    @staticmethod
    def of(currencies: list[dict[str, Any]]) -> Context:
        """Return the context of a file, from its `currencies`."""
        return Context({item["code"]: int(item["minor_digits"]) for item in currencies})


def number(value: int) -> str:
    """Write an integer with a comma between thousands."""
    return f"{value:,}"


def date(value: str) -> str:
    """Write a date, given as YYYY-MM-DD, as `1 January 2026`."""
    year, month, day = value.split("-")
    return f"{int(day)} {MONTHS[int(month) - 1]} {year}"


def words(name: str) -> str:
    """Write a kebab-case or snake_case name as words."""
    return name.replace("-", " ").replace("_", " ")


def label(name: str) -> str:
    """Write a name as words, with a capital first letter."""
    text = words(name)
    return text[:1].upper() + text[1:]


def plural(count: int, unit: str) -> str:
    """Write a count and its unit, with an s unless the count is one."""
    return f"{number(count)} {unit}" if count == 1 else f"{number(count)} {unit}s"


def decimal(amount: int, digits: int) -> str:
    """Write an integer of minor units as a decimal number with that many digits."""
    if digits == 0:
        return number(amount)
    whole, part = divmod(abs(amount), 10**digits)
    sign = "-" if amount < 0 else ""
    return f"{sign}{number(whole)}.{part:0{digits}d}"


def is_age(shape: Shape) -> bool:
    """Say whether a shape is an age: a structure of years and months."""
    return shape["type"] == "structure" and tuple(f["key"] for f in shape["fields"]) == AGE_FIELDS


UNQUALIFIED_DAYS = frozenset({"unqualified-day", "unqualified_day"})
"""Core's unit for days that a text counts without calling them calendar or working days."""
NOT_SAID = "the text does not say calendar or working days"
"""What goes with such days wherever they are shown, so that they are read as neither kind."""


def period(value: Mapping[str, Any], *, many: bool = False) -> str:
    """Write Core's Period, as one of it or, with `many`, as several."""
    case = str(value["case"])
    s = "s" if many else ""
    if case == "working-day":
        return f"working day{s} (of a {value['per_week']}-day week)"
    if case in UNQUALIFIED_DAYS:
        return f"day{s} ({NOT_SAID})"
    return words(case) + s


def money(value: Mapping[str, Any], context: Context) -> str:
    """Write an amount of money in its own currency, such as `12.50 ZZD`."""
    code = str(value["currency"])
    return f"{decimal(int(value['minor']), context.minor_digits.get(code, 0))} {code}"


def ratio(value: Mapping[str, Any]) -> str:
    """Write a ratio: as a percentage when it is out of 100, 1,000 or 10,000."""
    num, den = int(value["num"]), int(value["den"])
    for digits, base in enumerate((100, 1000, 10000)):
        if den == base:
            return f"{decimal(num, digits)}%"
    return f"{number(num)}/{number(den)}"


def duration(value: Mapping[str, Any]) -> str:
    """Write Core's Duration, such as `5 years`."""
    count = int(value["count"])
    return f"{number(count)} {period(value['unit'], many=count != 1)}"


def actor(value: Mapping[str, Any]) -> str:
    """Write Core's Actor: its name where the text names it, or the kind."""
    name = value.get("name")
    return str(name) if name else words(str(value["case"]))


def vote_threshold(value: Mapping[str, Any]) -> str:
    """Write Core's VoteThreshold, such as `at least 2/3 of all members`."""
    bound = "at least" if value["bound"] == "at-least" else "more than"
    return f"{bound} {ratio(value['share'])} of {words(str(value['base']))}"


def age(value: Mapping[str, Any]) -> str:
    """Write an age of years and months."""
    years, months = int(value["years"]), int(value["months"])
    if months == 0:
        return plural(years, "year")
    return f"{plural(years, 'year')} {plural(months, 'month')}"


def citation_place(cite: Mapping[str, Any]) -> str:
    """Write where a citation points: jurisdiction, provision, version date and language."""
    return f"{cite['jurisdiction']} {cite['provision']} @ {cite['version']} ({cite['language']})"


def target(value: Mapping[str, Any]) -> str:
    """Write Core's Target: who sets a rule that this tier leaves to someone else."""
    case = value["case"]
    if case == "tier":
        return f"the jurisdiction {value['jurisdiction']}"
    if case == "body":
        return actor(value["actor"])
    return "each jurisdiction below this one"


def blocker(value: Mapping[str, Any]) -> str:
    """Write one blocker: its kind, and the point it names."""
    case = str(value["case"])
    point = {
        "human": lambda: f"“{value['standard']}”: {value['note']}",
        "fact": lambda: str(value["name"]),
        "gap": lambda: str(value["what"]),
        "outside": lambda: f"{words(str(value['kind']))}: {value['what']}",
    }[case]()
    return f"{BLOCKER_WORDS[case]} ({point})"


def outcome(value: Mapping[str, Any], item: Shape, context: Context) -> str:
    """Write an outcome: its value when determined, and otherwise which kind of no-answer."""
    case = str(value["case"])
    if case == "determined":
        return text(value["value"], item, context)
    if case == "undetermined":
        return "Undetermined: " + "; ".join(blocker(b) for b in value["blockers"])
    if case == "not-applicable":
        return f"Not applicable: {value['why']}"
    if case == "delegated":
        return f"Delegated to {target(value['to'])}"
    return "No written rule"


def _structure(value: Mapping[str, Any], shape: Shape, context: Context) -> str:
    if is_age(shape):
        return age(value)
    parts = [
        f"{words(field['key'])}: {text(value[field['key']], field['shape'], context)}"
        for field in shape["fields"]
    ]
    return "; ".join(parts)


def _variant(value: Mapping[str, Any], shape: Shape, context: Context) -> str:
    case = next(c for c in shape["cases"] if c["case"] == value["case"])
    if not case["fields"]:
        return words(case["case"])
    parts = [
        f"{words(field['key'])}: {text(value[field['key']], field['shape'], context)}"
        for field in case["fields"]
    ]
    return f"{words(case['case'])} ({'; '.join(parts)})"


def _narrowed(value: Mapping[str, Any], shape: Shape, context: Context) -> str:
    headline = outcome(value["headline"], shape["headline"], context)
    effective = outcome(value["effective"], shape["effective"], context)
    return f"headline: {headline}; effective: {effective}"


def _list(value: list[Any], shape: Shape, context: Context) -> str:
    if not value:
        return "none"
    return "; ".join(text(item, shape["item"], context) for item in value)


def _option(value: object, shape: Shape, context: Context) -> str:
    return "none" if value is None else text(value, shape["item"], context)


WRITERS: dict[str, Callable[[Any, Shape, Context], str]] = {
    "boolean": lambda value, _shape, _context: "Yes" if value else "No",
    "integer": lambda value, _shape, _context: number(int(value)),
    "string": lambda value, _shape, _context: str(value),
    "date": lambda value, _shape, _context: date(str(value)),
    "money": lambda value, _shape, context: money(value, context),
    "rate": lambda value, _shape, context: (
        f"{money(value['amount'], context)} per {period(value['per'])}"
    ),
    "ratio": lambda value, _shape, _context: ratio(value),
    "duration": lambda value, _shape, _context: duration(value),
    "vote-threshold": lambda value, _shape, _context: vote_threshold(value),
    "actor": lambda value, _shape, _context: actor(value),
    "enumeration": lambda value, _shape, _context: words(str(value)),
    "outcome": lambda value, shape, context: outcome(value, shape["item"], context),
    "option": _option,
    "list": _list,
    "structure": _structure,
    "variant": _variant,
    "narrowed": _narrowed,
}


def text(value: Any, shape: Shape, context: Context) -> str:  # noqa: ANN401
    """Write a value of a shape in plain words, on one line."""
    return WRITERS[str(shape["type"])](value, shape, context)


@dataclass(frozen=True)
class Measure:
    """A value as a number on a named scale, so that values on the same scale compare."""

    amount: float
    unit: str


def _measure_rate(value: Mapping[str, Any], context: Context) -> Measure:
    code = str(value["amount"]["currency"])
    digits = context.minor_digits.get(code, 0)
    return Measure(int(value["amount"]["minor"]) / 10**digits, f"{code} per {period(value['per'])}")


def measure(  # noqa: PLR0911  (one return for each shape)
    value: Any,  # noqa: ANN401
    shape: Shape,
    context: Context,
) -> Measure | None:
    """Return a value as a number with its unit, or None when its shape is not a quantity.

    Two measures compare only when their units are the same: amounts in two
    currencies, or durations in two units, are never put on one scale.
    """
    kind = str(shape["type"])
    if kind == "integer":
        return Measure(float(value), "")
    if kind == "ratio":
        return Measure(PERCENT * int(value["num"]) / int(value["den"]), "%")
    if kind == "duration":
        return Measure(float(value["count"]), period(value["unit"], many=True))
    if kind == "money":
        code = str(value["currency"])
        return Measure(int(value["minor"]) / 10 ** context.minor_digits.get(code, 0), code)
    if kind == "rate":
        return _measure_rate(value, context)
    if is_age(shape):
        return Measure(int(value["years"]) + int(value["months"]) / 12, "years")
    return None


def choice(value: Any, shape: Shape) -> str | None:  # noqa: ANN401
    """Return the choice a value makes, or None when its shape is not a choice.

    A boolean, an enumeration, and a variant by its case are choices.
    """
    kind = str(shape["type"])
    if kind == "boolean":
        return "Yes" if value else "No"
    if kind == "enumeration":
        return label(str(value))
    if kind == "variant":
        return label(str(value["case"]))
    return None


def sort_key(name: str) -> str:
    """Return a key that sorts names by their letters, whatever accents they carry."""
    plain = unicodedata.normalize("NFKD", name)
    return "".join(c for c in plain if not unicodedata.combining(c)).casefold()
