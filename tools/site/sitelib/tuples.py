r"""Hold a value to a schema that also uses `prefixItems`, `not` and the class `\S`.

The audits' two schemas say what stands at each place of a list, such as the
citing text and then the cited one, and what a commit may not be. `jsonschema.py`
is a copy of the laws repository's validator and knows neither keyword, so this
adds them beside it and leaves the copy as it is. Any other keyword that
validator does not know is still refused, and none is skipped in silence.
"""

from __future__ import annotations

from collections.abc import Mapping

from sitelib import jsonschema

ADDED = ("prefixItems", "not")
SPACE = r"\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
r"""What `\s` holds in ECMA-262, spelled out as a class, which is what the validator asks for."""


def spelled_out(value: object) -> object:
    r"""Return a schema with `\S`, where a pattern uses it, written as the class it stands for."""
    if isinstance(value, Mapping):
        return {
            key: item.replace(r"\S", f"[^{SPACE}]")
            if key == "pattern" and isinstance(item, str)
            else spelled_out(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [spelled_out(item) for item in value]
    return value


class Validator(jsonschema.Validator):
    """The validator with `prefixItems`, `not`, and an `items` that is false."""

    def __init__(self, schema: Mapping[str, object]) -> None:
        """Keep the schema, once its patterns are spelled out and its keywords are known."""
        plain = spelled_out(schema)
        if not isinstance(plain, Mapping):
            raise jsonschema.SchemaError("a schema must be an object")
        super().__init__(plain)

    def _check_keywords(self, schema: object, where: str) -> None:
        if not isinstance(schema, Mapping):
            raise jsonschema.SchemaError(f"{where}: a schema must be an object")
        places = schema.get("prefixItems", [])
        if not isinstance(places, list):
            raise jsonschema.SchemaError(f"{where}/prefixItems: must be an array")
        if places and schema.get("items", False) is not False:
            raise jsonschema.SchemaError(f"{where}: items beside prefixItems must be false")
        for index, place in enumerate(places):
            self._check_keywords(place, f"{where}/prefixItems/{index}")
        if "not" in schema:
            self._check_keywords(schema["not"], f"{where}/not")
        left = {key: item for key, item in schema.items() if key not in ADDED}
        if left.get("items") is False:
            del left["items"]
        super()._check_keywords(left, where)

    def _errors(self, value: object, schema: Mapping[str, object], where: str) -> list[str]:
        found = super()._errors(value, schema, where)
        refused = schema.get("not")
        if isinstance(refused, Mapping) and not self._errors(value, refused, where):
            found.append(f"{where or 'the value'}: has a form that is refused")
        places = schema.get("prefixItems")
        if isinstance(value, list) and isinstance(places, list):
            for index, (item, place) in enumerate(zip(value, places, strict=False)):
                found += self._errors(item, place, f"{where}[{index}]")
        most = len(places) if isinstance(places, list) else 0
        if isinstance(value, list) and schema.get("items") is False and len(value) > most:
            found.append(f"{where or 'the value'}: must have at most {most} items")
        return found
