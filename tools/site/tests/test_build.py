"""Tests for the built site, from the real export and from the made-up one."""

from __future__ import annotations

import html
import re
import unittest
from pathlib import Path

import support
from sitelib import audit, build, values

ON_A_MAP = re.compile(r"""class="tile[^>]*data-id="ZZ""")
OUTSIDE = re.compile(r"""(?:src|href)=["']?https?://|url\(["']?https?://|@import""")
TOPIC = "labor.minimum-wage"


def pages(site: Path) -> list[Path]:
    return sorted(site.rglob("*.html"))


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class BothSites(unittest.TestCase):
    def test_no_broken_link_no_heavy_page_and_no_broken_html(self) -> None:
        self.assertEqual(audit.check(support.real_site()), [])
        self.assertEqual(audit.check(support.demo_site()), [])

    def test_every_page_carries_the_export_s_notice(self) -> None:
        for site, export in (
            (support.real_site(), support.real_export()),
            (support.demo_site(), support.demo_export()),
        ):
            notice = html.escape(support.read(export / "board.json")["notice"], quote=True)
            for page in pages(site):
                self.assertIn(notice, text(page), page)

    def test_a_page_loads_nothing_from_another_site(self) -> None:
        site = support.demo_site()
        for page in pages(site):
            for link in audit.read(page).loads:
                self.assertFalse(link.startswith(("http:", "https:", "//")), f"{page}: {link}")
        for path in [*site.rglob("*.css"), *site.rglob("*.js")]:
            self.assertIsNone(OUTSIDE.search(text(path)), path)

    def test_no_page_calls_a_reading_verified(self) -> None:
        for site in (support.real_site(), support.demo_site()):
            for page in pages(site):
                self.assertNotIn("verified", text(page).lower(), page)

    def test_the_export_is_served_beside_the_pages(self) -> None:
        for site, export in (
            (support.real_site(), support.real_export()),
            (support.demo_site(), support.demo_export()),
        ):
            for path in support.data_files(export):
                served = site / "data" / path.relative_to(export)
                self.assertEqual(served.read_bytes(), path.read_bytes())

    def test_a_folder_that_holds_something_is_refused(self) -> None:
        with self.assertRaises(build.BuildError):
            build.build(support.real_export(), support.SOURCE, support.real_site(), "")


class Numbers(unittest.TestCase):
    def test_the_headline_is_the_export_s_count_at_zero_and_with_work(self) -> None:
        for site, export in (
            (support.real_site(), support.real_export()),
            (support.demo_site(), support.demo_export()),
        ):
            totals = support.read(export / "board.json")["totals"]
            home = text(site / "index.html")
            self.assertIn(values.number(totals["left"]), home)
            self.assertIn(values.number(totals["cells"]), home)

    def test_a_count_the_export_does_not_give_is_not_shown_as_zero(self) -> None:
        totals = support.read(support.real_export() / "board.json")["totals"]
        self.assertIsNone(totals["claimed"])
        self.assertIn("Claims are not open yet", text(support.real_site() / "index.html"))


class MadeUp(unittest.TestCase):
    def test_every_page_of_the_made_up_site_says_so(self) -> None:
        for page in pages(support.demo_site()):
            self.assertIn('class="fixture"', text(page), page)

    def test_no_page_of_the_real_site_says_so(self) -> None:
        for page in pages(support.real_site()):
            self.assertNotIn('class="fixture"', text(page), page)


class Invented(unittest.TestCase):
    def test_the_invented_places_are_on_no_map(self) -> None:
        for site in (support.real_site(), support.demo_site()):
            for page in (site / "index.html", site / "compare" / TOPIC / "index.html"):
                self.assertIn('class="tile', text(page), page)
                self.assertIsNone(ON_A_MAP.search(text(page)), page)

    def test_their_pages_say_that_the_law_is_invented(self) -> None:
        for site in (support.real_site(), support.demo_site()):
            for path in ("jurisdictions/ZZ", "jurisdictions/ZZ/harbour", f"cells/ZZ/{TOPIC}"):
                self.assertIn('class="invented"', text(site / path / "index.html"), path)


class Compare(unittest.TestCase):
    def test_only_a_merged_cell_is_drawn_as_an_answer(self) -> None:
        for site, export in (
            (support.real_site(), support.real_export()),
            (support.demo_site(), support.demo_export()),
        ):
            matrix = support.read(export / "matrix" / TOPIC / "1.json")
            answered = sum(row["in_total"] for row in matrix["rows"])
            page = text(site / "compare" / TOPIC / "index.html")
            self.assertEqual(page.count('class="tile has '), answered)

    def test_the_page_links_to_the_file_behind_it(self) -> None:
        page = text(support.demo_site() / "compare" / TOPIC / "index.html")
        self.assertIn(f"data/matrix/{TOPIC}/1.json", page)


if __name__ == "__main__":
    unittest.main()
