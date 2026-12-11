"""Tests of the Leaderboard and the feed: every row is a record of the data, or is not shown."""

from __future__ import annotations

import copy
import dataclasses
import re
import unittest

import support
from sitelib import dots
from sitelib.pages import home, leaderboard
from sitelib.shell import MENU, Site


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

    def without(self, site: Site) -> Site:
        """Return the site with a board written before the three counts were added."""
        board = copy.deepcopy(dict(site.export.board))
        del board["totals"]["merged_cells"]
        del board["totals"]["jurisdictions"]["with_merged_cells"]
        for entry in board["jurisdictions"]:
            del entry["merged_cells"]
        return dataclasses.replace(site, export=dataclasses.replace(site.export, board=board))

    def test_both_boards_carry_them(self) -> None:
        for folder in (support.real_export(), support.demo_export()):
            board = support.read(folder / "board.json")
            self.assertIn("merged_cells", board["totals"])
            self.assertIn("with_merged_cells", board["totals"]["jurisdictions"])
            self.assertTrue(all("merged_cells" in entry for entry in board["jurisdictions"]))

    def test_they_are_said_as_the_board_gives_them(self) -> None:
        site = support.site(made_up=True)
        board = copy.deepcopy(dict(site.export.board))
        board["totals"]["merged_cells"] = 7654
        board["totals"]["jurisdictions"]["with_merged_cells"] = 321
        for entry in board["jurisdictions"]:
            if entry["progress"]["count"]:
                entry["merged_cells"] = 987
        given = dataclasses.replace(site, export=dataclasses.replace(site.export, board=board))
        places = str(leaderboard.places(given, "../"))
        self.assertIn("7,654 cells merged, in 321 jurisdictions.", places)
        self.assertIn("· 987 merged", places)
        self.assertTrue(
            home.stage_count(board["totals"]["jurisdictions"]).startswith("321 with merged")
        )
        self.assertIn("7,654", str(home.numbers(board["totals"])))

    def test_the_page_says_the_made_up_board_s_own_counts(self) -> None:
        totals = support.read(support.demo_export() / "board.json")["totals"]
        page = support.page(support.demo_site(), "leaderboard")
        cells = f"{totals['merged_cells']:,}"
        places = f"{totals['jurisdictions']['with_merged_cells']:,}"
        self.assertIn(f"{cells} cells merged, in {places} jurisdictions.", page)

    def test_a_board_without_them_gets_no_count_in_their_place(self) -> None:
        old = self.without(support.site(made_up=True))
        places = str(leaderboard.places(old, "../"))
        self.assertIn("lead-list", places)
        self.assertNotIn("merged", places)
        self.assertNotIn("merged", home.stage_count(old.export.board["totals"]["jurisdictions"]))
        self.assertNotIn("cells merged", str(home.numbers(old.export.board["totals"])))

    def test_a_ring_follows_the_board_s_count_and_else_the_cells_states(self) -> None:
        entry = {
            "progress": {"count": 0, "of": 2},
            "cells": [{"state": "L1"}, {"state": "open"}],
        }
        self.assertEqual(dots.standing(entry)[0], "started")
        self.assertEqual(dots.standing({**entry, "merged_cells": 1})[0], "started")
        self.assertEqual(dots.standing({**entry, "merged_cells": 0})[0], "unlit")
        bare = {"progress": {"count": 0, "of": 2}, "cells": [{"state": "open"}]}
        self.assertEqual(dots.standing(bare)[0], "unlit")
        self.assertEqual(
            dots.standing({**bare, "merged_cells": 1}), ("started", dots.STARTED_PLAIN)
        )
        lit = {**entry, "progress": {"count": 1, "of": 2}, "merged_cells": 0}
        self.assertEqual(dots.standing(lit)[0], "lit")

    def test_the_invented_place_is_a_ring_by_the_board_s_count(self) -> None:
        board = support.read(support.real_export() / "board.json")
        zedland = next(e for e in board["jurisdictions"] if e["jurisdiction"] == "ZZ")
        self.assertGreater(zedland["merged_cells"], 0)
        self.assertEqual(zedland["progress"]["count"], 0)
        self.assertEqual(dots.standing(zedland)[0], "started")


if __name__ == "__main__":
    unittest.main()
