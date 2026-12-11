"""Tests of About: each step shows the worked example from its data file, labelled as invented."""

from __future__ import annotations

import dataclasses
import unittest

import support
from sitelib.pages import about


class About(unittest.TestCase):
    def test_the_example_is_shown_from_its_cell_file_and_called_invented(self) -> None:
        cell = support.read(support.real_export() / "cells" / "ZZ" / "labor.minimum-wage.json")
        self.assertTrue(cell["invented"])
        version = about.in_force_then(cell)
        assert version is not None
        quote = version["general"]["basis"][0]["quote"]
        for built in (support.real_site(), support.demo_site()):
            page = support.page(built, "about")
            with self.subTest(site=built.name):
                self.assertIn(quote, page)
                self.assertIn("The example is invented.", page)
                self.assertGreaterEqual(page.count("invented law"), 5)
                self.assertIn('href="../cells/ZZ/labor.minimum-wage/"', page)

    def test_without_the_example_the_walk_stands_and_shows_no_piece_of_it(self) -> None:
        site = support.site(made_up=False)
        cells = {key: value for key, value in site.export.cells.items() if key != about.EXAMPLE}
        bare = dataclasses.replace(site, export=dataclasses.replace(site.export, cells=cells))
        content = about.page(bare).content
        self.assertIn("One question, one place", content)
        self.assertNotIn("Worked example", content)
        self.assertNotIn("walk-question", content)

    def test_it_names_the_four_marks_of_a_merged_cell_and_the_limits(self) -> None:
        page = support.page(support.real_site(), "about")
        for words in (
            "Merged, level not recorded yet",
            "Kernel-checked, single reading",
            "Kernel-checked, two independent readings",
            "Reviewed by a named expert",
            "Not legal advice",
        ):
            self.assertIn(words, page)

    def test_the_menu_links_to_it_from_every_page(self) -> None:
        for built in (support.real_site(), support.demo_site()):
            self.assertIn('href="./about/"', (built / "index.html").read_text(encoding="utf-8"))
            self.assertIn('href="../about/"', support.page(built, "join"))


if __name__ == "__main__":
    unittest.main()
