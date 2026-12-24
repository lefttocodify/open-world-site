"""Tests of the Leaderboard and the feed: every row is a record of the data, or is not shown."""

from __future__ import annotations

import copy
import dataclasses
import re
import unittest
from typing import Any

import support
from sitelib import contracts, dots, jsonschema
from sitelib.pages import cell as cells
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


PERSON = re.compile(
    r'<li><span class="lead-rank">([^<]*)</span><span class="lead-name">([^<]*)</span>'
    r'<span class="lead-count">([^<]*)</span>'
)
"""A row of People: the rank, the account and its points."""


def with_board(site: Site, board: dict[str, Any]) -> Site:
    """Return the site as it would be with another board."""
    return dataclasses.replace(site, export=dataclasses.replace(site.export, board=board))


def at_zero(site: Site) -> Site:
    """Return the site as it is before any cell of a real place is merged."""
    board = copy.deepcopy(dict(site.export.board))
    board["totals"]["merged_cells"] = 0
    board["totals"]["jurisdictions"]["with_merged_cells"] = 0
    for entry in board["jurisdictions"]:
        if not entry["invented"]:
            entry["merged_cells"] = 0
            for cell in entry["cells"]:
                cell["state"] = "open"
    invented = {key: cell for key, cell in site.export.cells.items() if cell["invented"]}
    return dataclasses.replace(
        site, export=dataclasses.replace(site.export, board=board, cells=invented)
    )


class Leaderboard(unittest.TestCase):
    def test_at_zero_it_says_so_and_lists_no_place_and_no_record(self) -> None:
        site = at_zero(support.site(made_up=False))
        places = str(leaderboard.places(site, "../"))
        feed = str(leaderboard.feed(site, "../"))
        self.assertIn("No place has a merged cell yet.", places)
        self.assertIn("No cell of a real place has been merged yet.", feed)
        self.assertNotIn("lead-list", places)
        self.assertNotIn("feed-list", feed)
        self.assertNotIn("Zedland", places + feed)

    def test_a_merged_cell_with_no_record_lists_its_place_and_says_so(self) -> None:
        board = support.read(support.real_export() / "board.json")
        page = support.page(support.real_site(), "leaderboard")
        rows = re.findall(r'class="lead-name" href="\.\./jurisdictions/([^/"]+)/"', page)
        counted = [
            entry["jurisdiction"]
            for entry in board["jurisdictions"]
            if not entry["invented"] and entry["merged_cells"]
        ]
        self.assertTrue(rows)
        self.assertEqual(sorted(rows), sorted(counted))
        self.assertNotIn("No place has a merged cell yet.", page)
        self.assertNotIn("No cell of a real place has been merged yet.", page)
        self.assertIn(leaderboard.NO_RECORD, page)
        self.assertIn(leaderboard.NO_CREDIT, page)
        self.assertNotIn("lead-accounts", page)
        self.assertNotIn("feed-list", page)
        self.assertNotIn("Zedland", page)

    def test_people_lists_each_account_with_the_board_s_points_in_its_order(self) -> None:
        listed = support.read(support.demo_export() / "board.json")["contributors"]
        self.assertGreater(len(listed), 5)
        self.assertLess(len({entry["rank"] for entry in listed}), len(listed))
        page = support.page(support.demo_site(), "leaderboard")
        rows = PERSON.findall(page.partition('id="people-title"')[2].partition("</section>")[0])
        self.assertEqual(
            rows,
            [
                (
                    str(entry["rank"]),
                    entry["account"]["login"],
                    f"{entry['paid']:,} point{'' if entry['paid'] == 1 else 's'} paid · "
                    f"{entry['pending']:,} pending",
                )
                for entry in listed
            ],
        )
        self.assertNotIn(leaderboard.NO_CREDIT, page)

    def test_people_says_so_while_the_board_carries_no_points(self) -> None:
        site = support.site(made_up=False)
        self.assertIsNone(site.export.board["contributors"])
        older = {key: value for key, value in site.export.board.items() if key != "contributors"}
        for board in (site.export.board, older):
            said = str(leaderboard.people(with_board(site, board), "../"))
            self.assertIn(leaderboard.NO_CREDIT, said)
            self.assertNotIn("lead-list", said)

    def test_people_tells_points_that_are_nobody_s_from_points_not_recorded(self) -> None:
        site = support.site(made_up=False)
        said = str(
            leaderboard.people(with_board(site, site.export.board | {"contributors": []}), "")
        )
        self.assertIn(leaderboard.NO_POINTS, said)
        self.assertNotIn(leaderboard.NO_CREDIT, said)
        self.assertNotIn("lead-list", said)

    def test_a_board_may_pay_for_findings_checked(self) -> None:
        board = copy.deepcopy(support.read(support.demo_export() / "board.json"))
        rules = board["contributors"][0]["rules"]
        rules += [
            {"rule": "finding_check", "paid": 1, "pending": 0},
            {"rule": "misreading", "paid": 3, "pending": 0},
        ]
        self.assertEqual(contracts.errors("board", board), [])
        site = with_board(support.site(made_up=True), board)
        said = str(leaderboard.people(site, "../"))
        self.assertIn("<li><b>1</b> for findings checked</li>", said)
        self.assertIn("<li><b>3</b> for misreadings found</li>", said)
        self.assertEqual(said.count("<ol"), 1)
        rules.append({"rule": "finding", "paid": 1, "pending": 0})
        self.assertNotEqual(contracts.errors("board", board), [])

    def test_each_rule_of_the_contract_has_words_of_its_own(self) -> None:
        schema = support.read(support.SCHEMAS / "board.schema.json")
        self.assertEqual(set(leaderboard.RULE_WORDS), set(schema["$defs"]["rule"]["enum"]))

    def test_a_row_shows_the_points_of_each_rule_as_the_board_gives_them(self) -> None:
        said = leaderboard.earned([{"rule": "cell", "paid": 1200, "pending": 7}])
        self.assertIn("<li><b>1,200</b> (+ 7 pending) for cells</li>", str(said))
        self.assertIsNone(leaderboard.earned([]))

    def test_people_shows_a_removed_account_and_no_more_rows_than_it_may(self) -> None:
        site = support.site(made_up=True)
        (first, *_) = site.export.board["contributors"]
        gone = first | {"account": {"account_id": 7, "login": None}}
        many = [gone] + [first] * leaderboard.PEOPLE_SHOWN
        said = str(
            leaderboard.people(with_board(site, site.export.board | {"contributors": many}), "../")
        )
        rows = PERSON.findall(said)
        self.assertEqual(len(rows), leaderboard.PEOPLE_SHOWN)
        self.assertEqual(rows[0][1], leaderboard.REMOVED)
        self.assertIn('href="../data/board.json"', said)

    def test_one_cell_in_one_jurisdiction_is_said_without_an_s(self) -> None:
        one = {"merged_cells": 1, "jurisdictions": {"with_merged_cells": 1}}
        self.assertIn("1 cell merged, in 1 jurisdiction.", str(leaderboard.merged(one)))
        totals = support.read(support.real_export() / "board.json")["totals"]
        self.assertIn("cells merged</dt>", str(home.numbers(totals)))
        self.assertIn(">cell merged</dt>", str(home.numbers({**totals, "merged_cells": 1})))
        many = {"merged_cells": 1234, "jurisdictions": {"with_merged_cells": 2}}
        self.assertIn("1,234 cells merged, in 2 jurisdictions.", str(leaderboard.merged(many)))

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

    def test_a_withdrawn_record_is_not_in_the_feed_and_is_marked_on_its_cell(self) -> None:
        site = support.site(made_up=True)
        held = copy.deepcopy(site.export.cells)
        cell = next(c for c in held.values() if not c["invented"] and len(c["contributors"]) > 1)
        gone, kept = cell["contributors"][0], cell["contributors"][1]
        for other in held.values():
            for entry in other["contributors"]:
                if entry["account"] == gone["account"] and entry is not gone:
                    entry["account"] = kept["account"]
        gone["withdrawn"] = {
            "date": "2026-12-10",
            "commit": gone["commit"],
            "reason": "invented-source",
        }
        validator = jsonschema.Validator(support.read(support.SCHEMAS / "cell.schema.json"))
        self.assertEqual(validator.errors(cell), [])
        given = dataclasses.replace(site, export=dataclasses.replace(site.export, cells=held))
        self.assertIn(gone["account"]["login"], str(leaderboard.feed(site, "../")))
        self.assertNotIn(gone["account"]["login"], str(leaderboard.feed(given, "../")))
        record = str(cells.record(cell))
        (row,) = (r for r in record.split("<tr>") if gone["account"]["login"] in r)
        self.assertIn('<span class="badge">Withdrawn</span>', row)
        self.assertIn(", withdrawn 10 December 2026", row)
        self.assertEqual(record.count("Withdrawn"), 1)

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
