"""Tests of the Leaderboard and the feed: every row is a record of the data, or is not shown."""

from __future__ import annotations

import copy
import dataclasses
import re
import unittest

import support
from sitelib.pages import home, leaderboard
from sitelib.shell import MENU


class Menu(unittest.TestCase):
    def test_every_item_of_the_menu_is_a_page_of_both_sites(self) -> None:
        for built in (support.real_site(), support.demo_site()):
            page = support.page(built, "about")
            for name, target in MENU:
                with self.subTest(site=built.name, item=name):
                    self.assertIn(f'href="../{target}"', page)
                    self.assertTrue((built / target / "index.html").is_file())


class Leaderboard(unittest.TestCase):
    def test_at_zero_it_says_so_and_lists_no_place_and_no_record(self) -> None:
        page = support.page(support.real_site(), "leaderboard")
        self.assertIn("No place has a merged cell yet.", page)
        self.assertIn("No cell of a real place has been merged yet.", page)
        self.assertIn("Credit is not recorded yet.", page)
        self.assertNotIn("lead-list", page)
        self.assertNotIn("feed-list", page)
        self.assertNotIn("Zedland", page)

    def test_a_place_s_row_shows_the_board_s_own_count(self) -> None:
        board = support.read(support.demo_export() / "board.json")
        page = support.page(support.demo_site(), "leaderboard")
        rows = re.findall(
            r'class="lead-name" href="\.\./jurisdictions/([^/"]+)/".*?(\d+) of (\d+) done', page
        )
        self.assertTrue(rows)
        entries = {entry["jurisdiction"]: entry for entry in board["jurisdictions"]}
        counts = []
        for place, count, of in rows:
            progress = entries[place]["progress"]
            self.assertEqual((int(count), int(of)), (progress["count"], progress["of"]))
            self.assertFalse(entries[place]["invented"])
            counts.append(int(count))
        self.assertEqual(counts, sorted(counts, reverse=True))

    def test_the_feed_lists_records_of_the_cell_files_newest_first(self) -> None:
        page = support.page(support.demo_site(), "leaderboard")
        feed = page[page.index('class="feed-list"') :]
        dates = re.findall(r'<time datetime="([^"]+)"', feed)
        self.assertTrue(dates)
        self.assertEqual(dates, sorted(dates, reverse=True))
        logins = {
            entry["account"]["login"]
            for path in support.data_files(support.demo_export() / "cells")
            for entry in support.read(path)["contributors"]
        }
        shown = set(re.findall(r'class="feed-says"><b>([^<]+)</b>', feed))
        self.assertTrue(shown)
        self.assertLessEqual(shown, logins)
        self.assertNotIn("cells/ZZ", feed)

    def test_the_feed_has_words_for_every_role_of_the_contract(self) -> None:
        schema = support.read(support.SCHEMAS / "cell.schema.json")
        roles = schema["$defs"]["contributor"]["properties"]["role"]["enum"]
        self.assertEqual(set(roles), set(leaderboard.ROLE_WORDS))


class MergedCounts(unittest.TestCase):
    """The board's optional counts of merged cells are shown where given, and never worked out."""

    def test_a_board_without_them_gets_no_line(self) -> None:
        totals = support.read(support.demo_export() / "board.json")["totals"]
        self.assertNotIn("merged_cells", totals)
        self.assertIsNone(leaderboard.merged(totals))
        self.assertNotIn("merged", home.stage_count(totals["jurisdictions"]))
        self.assertNotIn("lead-merged", support.page(support.demo_site(), "leaderboard"))

    def test_a_board_with_them_has_them_said_as_given(self) -> None:
        totals = copy.deepcopy(support.read(support.demo_export() / "board.json")["totals"])
        totals["merged_cells"] = 7654
        totals["jurisdictions"]["with_merged_cells"] = 321
        line = str(leaderboard.merged(totals))
        self.assertIn("7,654 cells merged, in 321 jurisdictions.", line)
        self.assertTrue(home.stage_count(totals["jurisdictions"]).startswith("321 with merged"))

    def test_a_place_s_row_says_its_count_where_the_board_gives_it(self) -> None:
        site = support.site(made_up=True)
        board = copy.deepcopy(dict(site.export.board))
        for entry in board["jurisdictions"]:
            if entry["progress"]["count"]:
                entry["merged_cells"] = 987
        given = dataclasses.replace(site, export=dataclasses.replace(site.export, board=board))
        self.assertIn("· 987 merged", str(leaderboard.places(given, "../")))
        self.assertNotIn(" merged<", str(leaderboard.places(site, "../")))


if __name__ == "__main__":
    unittest.main()
