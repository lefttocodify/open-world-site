"""Tests of About: each step shows the worked example from its data file, labelled as invented."""

from __future__ import annotations

import dataclasses
import unittest

import support
from sitelib import shell
from sitelib.pages import about

FOOTER = '<footer class="foot">'
CONTACT = f'Contact: <a href="mailto:{shell.CONTACT}">{shell.CONTACT}</a>'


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

    def test_it_ends_with_the_contact_address_and_the_footer_gives_it_again(self) -> None:
        for built in (support.real_site(), support.demo_site()):
            content, _, footer = support.page(built, "about").partition(FOOTER)
            with self.subTest(site=built.name):
                self.assertIn(f'<p class="about-contact">{CONTACT}</p>', content)
                self.assertEqual(content.count(shell.CONTACT), 2)
                self.assertEqual(footer.count(CONTACT), 1)

    def test_the_menu_links_to_it_from_every_page(self) -> None:
        for built in (support.real_site(), support.demo_site()):
            self.assertIn('href="./about/"', (built / "index.html").read_text(encoding="utf-8"))
            self.assertIn('href="../about/"', support.page(built, "join"))


class Contact(unittest.TestCase):
    def test_the_footer_of_every_page_gives_the_address_as_a_link_to_write_to(self) -> None:
        for built in (support.real_site(), support.demo_site()):
            pages = sorted(built.rglob("*.html"))
            self.assertIn(built / "404.html", pages)
            for page in pages:
                content, _, footer = page.read_text(encoding="utf-8").partition(FOOTER)
                self.assertEqual(footer.count(CONTACT), 1, page)
                self.assertEqual(footer.count(shell.CONTACT), 2, page)
                if page.parent.name != "about":
                    self.assertNotIn(shell.CONTACT, content, page)

    def test_the_address_is_written_in_one_place(self) -> None:
        self.assertRegex(shell.CONTACT, r"^[a-z]+@lefttocodify\.com$")
        folders = (support.SOURCE, support.TOOLS / "sitelib", support.TOOLS / "fixtures")
        held = [
            path.relative_to(support.ROOT).as_posix()
            for folder in folders
            for path in sorted(folder.rglob("*"))
            if path.is_file()
            and path.suffix != ".pyc"
            and b"@lefttocodify.com" in path.read_bytes()
        ]
        self.assertEqual(held, ["tools/site/sitelib/shell.py"])


if __name__ == "__main__":
    unittest.main()
