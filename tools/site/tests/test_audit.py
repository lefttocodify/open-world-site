"""Tests for the check of a built site: each kind of problem is found, and a sound page is not."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401  (puts the site's modules on the path)
from sitelib import audit

PAGE = '<!doctype html><html lang="en"><head><title>T</title></head><body>{}</body></html>'


def problems(body: str, budget: int = audit.PAGE_BUDGET, **others: str) -> list[str]:
    with tempfile.TemporaryDirectory() as folder:
        site = Path(folder)
        (site / "index.html").write_text(PAGE.format(body), encoding="utf-8")
        for name, text in others.items():
            path = site / name.replace("__", "/").replace("_", ".")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return audit.check(site, budget)


class Sound(unittest.TestCase):
    def test_a_sound_page_has_no_problem(self) -> None:
        body = '<p id="a">x<br><img src="a.png" alt=""></p><a href="#a">a</a><a href="b/">b</a>'
        other = PAGE.format('<a href="../index.html#a">back</a>')
        self.assertEqual(problems(body, a_png="", b__index_html=other), [])

    def test_a_link_that_leaves_the_site_is_not_followed(self) -> None:
        self.assertEqual(problems('<a href="https://example.org/x">x</a>'), [])

    def test_svg_may_close_an_element_in_its_tag(self) -> None:
        self.assertEqual(problems('<svg><circle r="1"/></svg>'), [])


class Broken(unittest.TestCase):
    def test_a_link_to_no_file(self) -> None:
        self.assertIn("leads to no file", problems('<a href="missing/">x</a>')[0])

    def test_a_link_that_runs_a_script(self) -> None:
        for link in ("javascript:alert(1)", " JavaScript:alert(1)", "vbscript:x", "file:///etc"):
            with self.subTest(link=link):
                self.assertIn("neither a file nor", problems(f'<a href="{link}">x</a>')[0])

    def test_a_link_to_an_id_the_page_lacks(self) -> None:
        self.assertIn("names an id", problems('<a href="#nowhere">x</a>')[0])

    def test_an_element_left_open(self) -> None:
        self.assertNotEqual(problems("<div><p>x</div>"), [])

    def test_an_id_twice(self) -> None:
        self.assertIn("twice", problems('<i id="a"></i><i id="a"></i>')[0])

    def test_an_image_without_alt(self) -> None:
        self.assertIn("no alt", problems('<img src="a.png">', a_png="")[0])

    def test_a_page_over_the_budget_with_what_it_loads(self) -> None:
        body = '<script src="big.js"></script>'
        self.assertEqual(problems(body, big_js="x" * 500), [])
        self.assertIn("weighs", problems(body, budget=400, big_js="x" * 500)[0])

    def test_a_cell_s_page_has_a_budget_of_its_own(self) -> None:
        heavy = PAGE.format("x" * 500)
        self.assertEqual(problems("", budget=400, cells__ZZ__topic__index_html=heavy), [])
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "cells" / "ZZ" / "topic" / "index.html"
            page.parent.mkdir(parents=True)
            page.write_text(heavy, encoding="utf-8")
            (found,) = audit.check(Path(folder), cell_budget=400)
        self.assertIn("cells/ZZ/topic/index.html: the page weighs", found)
        self.assertIn("over the 400 allowed", found)

    def test_a_folder_with_no_page(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            self.assertIn("holds no page", audit.check(Path(folder))[0])


if __name__ == "__main__":
    unittest.main()
