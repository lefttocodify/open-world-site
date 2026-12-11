"""Write HTML from Python values, escaping every string that is not already markup.

A page is built from `Markup` values. Plain strings are escaped when they are put
into an element or a template, so text from the data files can never become tags.
"""

from __future__ import annotations

import html
import re
from collections.abc import Iterable, Mapping

VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta"})
WEB = ("https://", "http://")
"""How a link's target must begin where the target comes from the data."""
PLACEHOLDER = re.compile(r"\{\{\s*([a-z][a-z0-9_]*)\s*\}\}")


class Markup(str):
    """A string that is already HTML, and is not escaped again."""

    __slots__ = ()


class TemplateError(Exception):
    """A template names a value that was not given."""


def escape(value: object) -> Markup:
    """Return a value as HTML text: markup as it is, anything else escaped."""
    if isinstance(value, Markup):
        return value
    return Markup(html.escape(str(value), quote=True))


def flatten(children: Iterable[object]) -> Markup:
    """Join children into markup. None and False are skipped, and lists are joined in turn."""
    parts: list[str] = []
    for child in children:
        if child is None or child is False:
            continue
        if isinstance(child, str):
            parts.append(escape(child))
        elif isinstance(child, Iterable):
            parts.append(flatten(child))
        else:
            parts.append(escape(child))
    return Markup("".join(parts))


def attribute_name(name: str) -> str:
    """Return the HTML name of a keyword: `cls` is class, and `data_id` is data-id."""
    if name == "cls":
        return "class"
    return name.rstrip("_").replace("_", "-")


def h(tag: str, *children: object, **attributes: object) -> Markup:
    """Return one element.

    An attribute whose value is None or False is left out, and True writes the
    bare name. A void element, such as `img`, takes no children.
    """
    parts = [tag]
    for name, value in attributes.items():
        if value is None or value is False:
            continue
        if value is True:
            parts.append(attribute_name(name))
        else:
            parts.append(f'{attribute_name(name)}="{escape(value)}"')
    opening = "<" + " ".join(parts) + ">"
    if tag in VOID:
        return Markup(opening)
    return Markup(f"{opening}{flatten(children)}</{tag}>")


def web_link(words: str, target: object, **attributes: object) -> Markup:
    """Return a link to a target that comes from the data, or its words where it is no web address.

    Only a target that starts with `https://` or `http://` becomes a link, so
    that no value in a data file can write a link that runs a script or opens a
    file. Any other target is shown as text beside the words.
    """
    address = str(target)
    if address.startswith(WEB):
        return h("a", words, href=address, **attributes)
    return h("span", words, ": ", address)


def fill(template: str, values: Mapping[str, object]) -> Markup:
    """Put values into a template at each `{{ name }}`, escaping those that are not markup.

    A value that is a list is joined, as the children of an element are.

    Raises:
        TemplateError: the template names a value that `values` does not hold.
    """

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in values:
            raise TemplateError(f"the template names {name}, which was not given")
        return flatten([values[name]])

    return Markup(PLACEHOLDER.sub(replace, template))
