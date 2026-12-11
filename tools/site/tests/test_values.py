"""Tests for the words a value of each shape is shown in."""

from __future__ import annotations

import unittest
from typing import Any

import support  # noqa: F401  (puts the site's modules on the path)
from sitelib import values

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


if __name__ == "__main__":
    unittest.main()
