"""Show an exported value as HTML, by its shape: a list as a list, a structure as its fields.

Like `values`, this reads only the shape, so it holds no knowledge of any topic.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sitelib import values
from sitelib.markup import Markup, h
from sitelib.values import Context, Shape


def no_answer(outcome: Mapping[str, Any]) -> Markup:
    """Return an outcome that is not determined: which kind of no-answer, and why."""
    case = str(outcome["case"])
    detail: list[Markup] = []
    if case == "undetermined":
        detail = [h("li", values.blocker(blocker)) for blocker in outcome["blockers"]]
    elif case == "not-applicable":
        detail = [h("li", str(outcome["why"]))]
    elif case == "delegated":
        detail = [h("li", f"Set by {values.target(outcome['to'])}.")]
    elif case == "no-rule":
        detail = [h("li", f"Searched: {term}") for term in outcome["searched"]]
    return h(
        "div",
        h("span", values.OUTCOME_WORDS[case], cls="kind"),
        h("span", values.OUTCOME_GLOSS[case], cls="gloss"),
        h("ul", detail) if detail else None,
        cls=f"no-answer no-answer-{case}",
    )


def outcome(
    value: Mapping[str, Any], item: Shape, context: Context, anchor: str | None = None
) -> Markup:
    """Return an outcome: its value when determined, and otherwise which kind of no-answer.

    With an anchor, each top field of the value gets an id, the anchor and then
    the field's key, so that another page can link to that part of the answer.
    """
    if value["case"] == "determined":
        return block(value["value"], item, context, anchor)
    return no_answer(value)


def fields(
    value: Mapping[str, Any],
    shapes: list[dict[str, Any]],
    context: Context,
    anchor: str | None = None,
) -> Markup:
    """Return the fields of a structure or of a variant's case, each named."""
    rows = [
        h(
            "div",
            h("dt", values.label(field["key"]), title=field["description"] or None),
            h("dd", block(value[field["key"]], field["shape"], context)),
            id=f"{anchor}-{field['key']}" if anchor else None,
        )
        for field in shapes
    ]
    return h("dl", rows, cls="fields")


def _variant(value: Mapping[str, Any], shape: Shape, context: Context) -> Markup:
    case = next(c for c in shape["cases"] if c["case"] == value["case"])
    name = h("span", values.label(case["case"]), cls="choice", title=case["description"] or None)
    if not case["fields"]:
        return name
    return h("div", name, fields(value, case["fields"], context), cls="variant")


def _narrowed(value: Mapping[str, Any], shape: Shape, context: Context) -> Markup:
    conditions = []
    for condition in value["conditions"]:
        accounted = condition["accounted"]
        if accounted["case"] == "found":
            said = f"found: {values.words(accounted['effect'])}"
        else:
            said = "searched, nothing found"
        conditions.append(h("li", f"{values.label(condition['kind'])}: {said}"))
    return h(
        "dl",
        h(
            "div",
            h("dt", "Headline"),
            h("dd", outcome(value["headline"], shape["headline"], context)),
        ),
        h(
            "div",
            h("dt", "In effect"),
            h("dd", outcome(value["effective"], shape["effective"], context)),
        ),
        h("div", h("dt", "Conditions checked"), h("dd", h("ul", conditions))),
        cls="fields",
    )


def block(  # noqa: PLR0911  (one return for each shape)
    value: Any,  # noqa: ANN401
    shape: Shape,
    context: Context,
    anchor: str | None = None,
) -> Markup:
    """Return a value of a shape as HTML. An anchor names the top fields of a structure."""
    kind = str(shape["type"])
    if kind == "outcome":
        return outcome(value, shape["item"], context, anchor)
    if kind == "option":
        if value is None:
            return h("span", "None", cls="none")
        return block(value, shape["item"], context, anchor)
    if kind == "list":
        if not value:
            return h("span", "None", cls="none")
        return h("ol", [h("li", block(item, shape["item"], context)) for item in value])
    if kind == "structure" and not values.is_age(shape):
        return fields(value, shape["fields"], context, anchor)
    if kind == "variant":
        return _variant(value, shape, context)
    if kind == "narrowed":
        return _narrowed(value, shape, context)
    return h("span", values.text(value, shape, context), cls="value")


ANCHOR = "says"
"""The id of the answer on a cell's page. A top field of it has this id, a hyphen and its key."""
SHOWN_ITEMS = 3
"""How many of a list's items a folded value names before it stops."""


def under(value: Any, shape: Shape) -> tuple[str, str] | None:  # noqa: ANN401
    """Return the first words of a value that has parts under it, and the count of them.

    A value written on one line, such as an amount or a choice without fields,
    has nothing under it, and gives None. A list is named by the choices its
    items make, where they make one.
    """
    kind = str(shape["type"])
    if kind == "variant":
        case = next(c for c in shape["cases"] if c["case"] == value["case"])
        if not case["fields"]:
            return None
        return values.label(case["case"]), values.plural(len(case["fields"]), "field")
    if kind == "list" and value:
        item = shape["item"]
        names = [values.label(each["case"]) for each in value] if item["type"] == "variant" else []
        words = ", ".join(names[:SHOWN_ITEMS]) + (" …" if len(names) > SHOWN_ITEMS else "")
        return words, values.plural(len(value), "item")
    if kind == "structure" and not values.is_age(shape):
        return "", values.plural(len(shape["fields"]), "field")
    return None


def folded(value: Any, shape: Shape, more: str) -> Markup | None:  # noqa: ANN401
    """Return a value with parts under it, folded for a table's cell, or None for a plain one.

    A folded value shows its first words and how many parts it has. It opens to
    a link to `more`, the place on the cell's own page where the whole tree is.
    The table's script reads the tree from there when the value is opened, so
    that a table of every jurisdiction does not carry every tree.
    """
    top = under(value, shape)
    if top is None:
        return None
    words, count = top
    return h(
        "details",
        h(
            "summary",
            h("span", words, cls="choice") if words else None,
            h("span", count, cls="parts"),
        ),
        h("p", h("a", "See the whole answer on its own page", href=more), cls="folded-more"),
        cls="folded",
    )


def plain(value: Any) -> str:  # noqa: ANN401
    """Write a value that has no shape, such as a topic's standard facts, in words."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, dict):
        if set(value) == {"case"}:
            return values.words(str(value["case"]))
        return ", ".join(f"{values.words(str(key))} {plain(item)}" for key, item in value.items())
    if isinstance(value, list):
        return ", ".join(plain(item) for item in value) or "none"
    if value is None:
        return "none"
    return str(value)
