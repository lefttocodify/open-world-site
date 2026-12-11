"""Tests for the words a value of each shape is shown in."""

from __future__ import annotations

import unittest
from typing import Any

import support  # noqa: F401  (puts the site's modules on the path)
from sitelib import show, values

CONTEXT = values.Context.of([{"code": "ZZD", "minor_digits": 2}])
RATE: dict[str, Any] = {"amount": {"currency": "ZZD", "minor": 1250}, "per": {"case": "hour"}}


class Words(unittest.TestCase):
    def test_numbers_and_dates(self) -> None:
        self.assertEqual(values.number(10535), "10,535")
        self.assertEqual(values.date("2026-12-11"), "11 December 2026")

    def test_money_uses_the_currency_s_minor_digits(self) -> None:
        self.assertEqual(values.decimal(1250, 2), "12.50")
        self.assertEqual(values.decimal(5, 0), "5")
        self.assertEqual(values.money(RATE["amount"], CONTEXT), "12.50 ZZD")
        self.assertEqual(values.text(RATE, {"type": "rate"}, CONTEXT), "12.50 ZZD per hour")

    def test_durations_and_ratios(self) -> None:
        self.assertEqual(values.duration({"count": 1, "unit": {"case": "year"}}), "1 year")
        working = {"count": 25, "unit": {"case": "working-day", "per_week": 5}}
        self.assertEqual(values.duration(working), "25 working days (of a 5-day week)")
        one = {"count": 1, "unit": {"case": "working-day", "per_week": 6}}
        self.assertEqual(values.duration(one), "1 working day (of a 6-day week)")

    def test_days_the_text_does_not_qualify_are_days_with_a_note(self) -> None:
        for case in ("unqualified_day", "unqualified-day"):
            with self.subTest(case=case):
                some = {"count": 30, "unit": {"case": case}}
                shown = values.duration(some)
                self.assertEqual(shown, f"30 days ({values.NOT_SAID})")
                self.assertNotIn("unqualified", shown)
                one = values.duration({"count": 1, "unit": {"case": case}})
                self.assertTrue(one.startswith("1 day ("), one)
                rate = {"amount": RATE["amount"], "per": {"case": case}}
                self.assertNotIn("unqualified", values.text(rate, {"type": "rate"}, CONTEXT))

    def test_days_of_each_kind_are_on_a_scale_of_their_own(self) -> None:
        shape = {"type": "duration"}
        units = {
            values.measure({"count": 30, "unit": unit}, shape, CONTEXT).unit  # type: ignore[union-attr]
            for unit in (
                {"case": "day"},
                {"case": "unqualified_day"},
                {"case": "working-day", "per_week": 5},
                {"case": "working-day", "per_week": 6},
            )
        }
        self.assertEqual(len(units), 4)
        self.assertIn("days", units)
        self.assertIn("working days (of a 5-day week)", units)
        self.assertIn(f"days ({values.NOT_SAID})", units)
        self.assertEqual(values.ratio({"num": 20, "den": 100}), "20%")
        self.assertEqual(values.ratio({"num": 2, "den": 3}), "2/3")

    def test_names_from_the_data(self) -> None:
        self.assertEqual(values.words("head-of-state"), "head of state")
        self.assertEqual(values.label("head_of_state"), "Head of state")
        self.assertEqual(values.plural(1, "day"), "1 day")
        self.assertEqual(values.plural(3, "day"), "3 days")

    def test_names_sort_by_their_letters(self) -> None:
        names = sorted(["Zambia", "Åland", "Algeria"], key=values.sort_key)
        self.assertEqual(names, ["Åland", "Algeria", "Zambia"])


class Measures(unittest.TestCase):
    def test_a_rate_is_a_number_with_its_unit(self) -> None:
        measure = values.measure(RATE, {"type": "rate"}, CONTEXT)
        self.assertEqual(measure, values.Measure(12.5, "ZZD per hour"))

    def test_a_shape_that_is_no_quantity_has_no_measure(self) -> None:
        self.assertIsNone(values.measure(True, {"type": "boolean"}, CONTEXT))


STEP: dict[str, Any] = {
    "type": "variant",
    "cases": [
        {
            "case": "decision",
            "description": "An actor decides alone.",
            "fields": [{"key": "actor", "description": "", "shape": {"type": "string"}}],
        },
        {"case": "referendum", "description": "", "fields": []},
    ],
}


class Folded(unittest.TestCase):
    def test_a_value_on_one_line_has_nothing_under_it(self) -> None:
        self.assertIsNone(show.under(RATE, {"type": "rate"}))
        self.assertIsNone(show.under({"case": "referendum"}, STEP))
        self.assertIsNone(show.under([], {"type": "list", "item": STEP}))
        self.assertIsNone(show.folded(RATE, {"type": "rate"}, "cells/ZZ/t/#says"))

    def test_a_choice_with_fields_is_named_with_their_count(self) -> None:
        self.assertEqual(
            show.under({"case": "decision", "actor": "a"}, STEP), ("Decision", "1 field")
        )

    def test_a_list_is_named_by_the_choices_of_its_first_items(self) -> None:
        steps = [{"case": "decision", "actor": "a"}, {"case": "referendum"}]
        shape = {"type": "list", "item": STEP}
        self.assertEqual(show.under(steps, shape), ("Decision, Referendum", "2 items"))
        self.assertEqual(
            show.under(steps * 2, shape), ("Decision, Referendum, Decision …", "4 items")
        )
        self.assertEqual(
            show.under(["a", "b"], {"type": "list", "item": {"type": "string"}}), ("", "2 items")
        )

    def test_a_folded_value_opens_to_a_link_to_its_tree(self) -> None:
        value = {"case": "decision", "actor": "the cabinet"}
        written = str(show.folded(value, STEP, "cells/ZZ/t/#says-step"))
        self.assertTrue(written.startswith('<details class="folded"><summary>'))
        self.assertIn('<a href="cells/ZZ/t/#says-step">', written)

    def test_an_anchor_names_the_top_fields_of_an_answer_and_no_deeper_one(self) -> None:
        shape = {
            "type": "structure",
            "fields": [{"key": "step", "description": "", "shape": STEP}],
        }
        written = show.block({"step": {"case": "decision", "actor": "a"}}, shape, CONTEXT, "says")
        self.assertEqual(written.count(" id="), 1)
        self.assertIn('<div id="says-step">', written)
        self.assertNotIn(" id=", show.block({"step": {"case": "referendum"}}, shape, CONTEXT))


if __name__ == "__main__":
    unittest.main()
