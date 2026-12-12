"""Tests for the built site, from the real export and from the made-up one."""

from __future__ import annotations

import html
import re
import unittest
from pathlib import Path
from typing import Any

import support
from sitelib import audit, build, dots, values

ON_A_MAP = re.compile(r"""class="tile[^>]*data-id="ZZ""")
OUTSIDE = re.compile(r"""(?:src|href)=["']?https?://|url\(["']?https?://|@import""")
TOPIC = "labor.minimum-wage"
TITLE = re.compile(r"<title>([^<]*)</title>")
FOLDED = re.compile(
    r"""<details class="folded"><summary>.*?</summary><p class="folded-more">"""
    r"""<a href="\.\./\.\./(cells/[^"#]+)/#([^"]+)">""",
    re.S,
)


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
        for site in (support.real_site(), support.real_site_with("open")):
            self.assertIn("<dt>claimed now</dt><dd>—</dd>", text(site / "index.html"))


class MadeUp(unittest.TestCase):
    def test_every_page_of_the_made_up_site_says_so(self) -> None:
        for page in pages(support.demo_site()):
            self.assertIn('class="fixture"', text(page), page)

    def test_no_page_of_the_real_site_says_so(self) -> None:
        for page in pages(support.real_site()):
            self.assertNotIn('class="fixture"', text(page), page)
            self.assertNotIn("Made-up", text(page), page)

    def test_every_title_of_the_made_up_site_begins_with_it(self) -> None:
        for page in pages(support.demo_site()):
            title = TITLE.search(text(page))
            self.assertIsNotNone(title, page)
            self.assertTrue(title and title[1].startswith("Made-up data · "), page)

    def test_the_banner_stays_at_the_top_of_the_window(self) -> None:
        rule = re.search(
            r"\.fixture\s*\{[^}]*\}", text(support.assets(support.demo_site()) / "site.css")
        )
        self.assertIsNotNone(rule)
        self.assertIn("position: sticky", rule[0] if rule else "")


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


class Started(unittest.TestCase):
    def test_a_place_with_merged_cells_and_none_done_is_a_ring(self) -> None:
        entry: dict[str, Any] = {"progress": {"count": 0, "of": 43}, "cells": [{"state": "open"}]}
        self.assertEqual(dots.standing(entry), ("unlit", None))
        self.assertEqual(dots.place_look(entry, 0.5, 0.5, 38)[0], "tile")
        entry["cells"].append({"state": "L1"})
        self.assertEqual(dots.standing(entry), ("started", "Merged, waiting for a second reading"))
        self.assertEqual(dots.place_look(entry, 0.5, 0.5, 38)[0], "tile started")
        entry["cells"].append({"state": "merged"})
        self.assertEqual(dots.standing(entry), ("started", "Merged, level not recorded yet"))
        entry["progress"]["count"] = 1
        self.assertEqual(dots.standing(entry), ("lit", None))
        self.assertEqual(dots.place_look(entry, 0.5, 0.5, 38)[0], "tile lit")

    def test_the_map_draws_each_place_as_its_cells_stand(self) -> None:
        board = support.read(support.demo_export() / "board.json")
        home = text(support.demo_site() / "index.html")
        seen = set()
        for entry in board["jurisdictions"]:
            tile = re.search(
                rf'''class="(tile[^"]*)"[^>]*data-id="{entry["jurisdiction"]}"''', home
            )
            if tile is None:
                continue
            drawn, _ = dots.standing(entry)
            seen.add(drawn)
            self.assertEqual("lit" in tile[1].split(), drawn == "lit", entry["jurisdiction"])
            self.assertEqual(
                "started" in tile[1].split(), drawn == "started", entry["jurisdiction"]
            )
        self.assertLessEqual({"lit", "unlit"}, seen)

    def test_the_real_map_draws_a_ring_where_the_board_counts_merged_cells(self) -> None:
        board = support.read(support.real_export() / "board.json")
        home = text(support.real_site() / "index.html")
        rings = set(re.findall(r'''class="tile started"[^>]*data-id="([^"]+)"''', home))
        counted = {
            entry["jurisdiction"]
            for entry in board["jurisdictions"]
            if not entry["invented"] and entry["merged_cells"] and not entry["progress"]["count"]
        }
        self.assertEqual(rings, counted)
        self.assertEqual(board["totals"]["done"], 0)
        self.assertNotIn('class="tile lit', home)
        zedland = text(support.real_site() / "jurisdictions/ZZ/index.html")
        self.assertIn("started", zedland)


class Versions(unittest.TestCase):
    """Styles, scripts and fonts are served from folders named by a hash of what they hold."""

    def test_a_page_names_its_styles_scripts_and_fonts_in_those_folders(self) -> None:
        for site in (support.real_site(), support.demo_site()):
            assets = support.assets(site).name
            (fonts,) = (path.name for path in (site / "fonts").iterdir())
            page = text(site / "about" / "index.html")
            named = re.findall(r'(?:href|src)="\.\./((?:assets|fonts)/[^"]+)"', page)
            self.assertGreaterEqual(len(named), 5)
            for name in named:
                self.assertTrue(name.startswith((f"assets/{assets}/", f"fonts/{fonts}/")), name)
                self.assertTrue((site / name).is_file(), name)

    def test_the_styles_name_each_font_in_the_fonts_folder(self) -> None:
        site = support.real_site()
        styles = support.assets(site) / "site.css"
        fonts = re.findall(r'url\("([^"]+\.woff2)"\)', text(styles))
        self.assertGreaterEqual(len(fonts), 9)
        for font in fonts:
            self.assertTrue((styles.parent / font).resolve().is_file(), font)
            self.assertTrue(font.startswith("../../fonts/"), font)

    def test_a_script_imports_only_from_its_own_folder(self) -> None:
        folder = support.assets(support.real_site())
        imports = 0
        for script in folder.glob("*.js"):
            for name in re.findall(r'from "([^"]+)"', text(script)):
                self.assertTrue(name.startswith("./"), name)
                self.assertTrue((folder / name).is_file(), name)
                imports += 1
        self.assertGreater(imports, 0)

    def test_a_changed_file_gives_another_folder(self) -> None:
        folder = support.scratch() / "versions" / "assets"
        folder.mkdir(parents=True)
        (folder / "a.css").write_text("a{}", encoding="utf-8")
        first = build.version_of(folder)
        self.assertEqual(first, build.version_of(folder))
        (folder / "a.css").write_text("a{color:red}", encoding="utf-8")
        second = build.version_of(folder)
        self.assertNotEqual(first, second)
        (folder / "a.css").rename(folder / "b.css")
        self.assertNotEqual(second, build.version_of(folder))


class Backdrop(unittest.TestCase):
    def test_the_land_is_a_file_of_the_site_s_own(self) -> None:
        for site in (support.real_site(), support.demo_site()):
            self.assertTrue((support.assets(site) / "land.svg").is_file())
            self.assertIn('url("land.svg")', text(support.assets(site) / "site.css"))
            self.assertIn("on-land", text(site / "index.html"))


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

    def test_the_file_and_the_citation_stand_over_the_table(self) -> None:
        page = text(support.demo_site() / "compare" / TOPIC / "index.html")
        tools = page[page.index('class="table-tools"') : page.index("<table")]
        self.assertIn("Download this table (JSON)", tools)
        self.assertIn(f'href="../../data/matrix/{TOPIC}/1.json" download', tools)
        self.assertIn('class="cite-as"', tools)

    def test_the_lowest_and_the_highest_answer_are_named_on_the_chart(self) -> None:
        page = text(support.demo_site() / "compare" / TOPIC / "index.html")
        self.assertIn("dist-end-low", page)
        self.assertIn("dist-end-high", page)

    def test_a_deep_answer_folds_in_the_table_to_a_link_to_its_tree(self) -> None:
        site = support.demo_site()
        found = 0
        for page in sorted((site / "compare").glob("*/index.html")):
            for path, part in FOLDED.findall(text(page)):
                cell = text(site / path / "index.html")
                self.assertIn(f' id="{part}">', cell, path)
                found += 1
        self.assertGreater(found, 0)


if __name__ == "__main__":
    unittest.main()
