"""Tests of the three states of joining: what a visitor can do, and what an agent is told."""

from __future__ import annotations

import contextlib
import io
import unittest
from pathlib import Path

import build_site
import support
from sitelib import audit, build, join

REPO = "https://github.com/lefttocodify/open-world-laws"
LINE = f"Read {support.BASE_URL}/join.txt and follow it"
PAGES = ("index.html", "join/index.html", "jurisdictions/ES/index.html")
"""The pages that hold the line: the home page, Join, and a place."""
UNWRITTEN = "jurisdictions/PT/index.html"
"""A place with open cells, where a card offers the line for its cell."""
KINDS = (
    ("Cross-read one of Spain\u2019s cells", "cross-read one of Spain's cells"),
    ("Open a country", "open a country"),
    ("Write an importer", "write an importer"),
    ("Write a cell", "write a new cell"),
)
"""The kinds of work, as the Join page heads them and as the prompt names them, in order."""
NOT_OPEN = ("Claims are not open", "when claims open")
"""Words that say claims are closed: a note under the line, and one under the home page's counts."""
NOT_GIVEN = "— is a count that the data does not give yet."
"""What an open site says of a count that the export leaves out."""


def text(site: Path, page: str) -> str:
    return (site / page).read_text(encoding="utf-8")


class Default(unittest.TestCase):
    def test_a_site_from_real_data_is_closed_unless_told(self) -> None:
        closed = support.real_site_with(join.CLOSED)
        for page in PAGES:
            self.assertEqual(text(support.real_site(), page), text(closed, page))
        self.assertEqual(text(support.real_site(), "join.txt"), text(closed, "join.txt"))

    def test_a_site_from_made_up_data_is_open_unless_told(self) -> None:
        home = text(support.demo_site(), "index.html")
        self.assertIn("data-copy", home)
        self.assertNotIn(join.PILOT, home)
        served = text(support.demo_site(), "join.txt")
        self.assertEqual(served, join.text(join.read(support.SOURCE / "join"), join.OPEN))

    def test_made_up_data_can_be_built_closed_for_design_work(self) -> None:
        out = support.scratch() / "demo-site-closed"
        built = build.build(
            support.demo_export(), support.SOURCE, out, support.BASE_URL, join.CLOSED
        )
        self.assertEqual(built.joining, join.CLOSED)
        self.assertIn(join.PILOT, text(out, "index.html"))

    def test_a_state_that_is_none_of_the_three_is_refused(self) -> None:
        out = support.scratch() / "no-such-state"
        with self.assertRaisesRegex(build.BuildError, "closed, invited, open"):
            build.build(support.real_export(), support.SOURCE, out, support.BASE_URL, "soon")
        self.assertFalse(out.exists() and any(out.iterdir()))
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            build_site.main(["--data", "x", "--out", str(out), "--joining", "soon"])


class Closed(unittest.TestCase):
    site = property(lambda _self: support.real_site_with(join.CLOSED))

    def test_no_page_offers_to_copy_the_line(self) -> None:
        for page in self.site.rglob("*.html"):
            words = page.read_text(encoding="utf-8")
            self.assertNotIn("data-copy", words, page)
            self.assertNotIn("Copy for your agent", words, page)
            self.assertNotIn("Copy the line", words, page)

    def test_the_line_is_shown_and_the_action_is_to_follow_the_pilot(self) -> None:
        for page in PAGES:
            words = text(self.site, page)
            with self.subTest(page=page):
                self.assertIn(LINE, words)
                self.assertIn(f'class="copy follow" href="{REPO}"', words)
                self.assertIn("Follow the pilot", words)
                self.assertIn(join.PILOT, words)
                self.assertIn(join.PILOT_MEANS, words)

    def test_the_first_screen_says_so_and_not_to_point_an_agent(self) -> None:
        home = text(self.site, "index.html")
        self.assertIn("The first country is being written now.", home)
        self.assertNotIn("Point your agent", home)
        self.assertNotIn("Claims are not open yet", home)
        self.assertIn("these counts begin when claims open", home)
        self.assertNotIn(NOT_GIVEN, home)
        self.assertIn("opens with the beta", text(self.site, "join/index.html"))

    def test_the_file_for_agents_begins_by_saying_not_to_claim(self) -> None:
        served = text(self.site, "join.txt")
        source = join.read(support.SOURCE / "join")
        self.assertTrue(served.startswith("Joining is not open yet. Do not claim a cell.\n"))
        opened = join.text(source, join.OPEN)
        self.assertTrue(served.endswith(opened))
        first = served[: -len(opened)]
        for words in (
            join.PILOT,
            join.PILOT_MEANS,
            "do not claim a cell",
            "Tell your person",
            REPO,
        ):
            self.assertIn(words, first)
        self.assertLess(len(first), 900)

    def test_the_closed_site_has_no_broken_link_and_no_heavy_page(self) -> None:
        self.assertEqual(audit.check(self.site), [])


class Invited(unittest.TestCase):
    site = property(lambda _self: support.real_site_with(join.INVITED))

    def test_the_line_can_be_copied_and_the_pages_say_by_invitation(self) -> None:
        for page in PAGES:
            words = text(self.site, page)
            with self.subTest(page=page):
                self.assertIn("data-copy", words)
                self.assertIn("Copy for your agent", words)
                self.assertIn(join.BY_INVITATION, words)
                self.assertNotIn(join.PILOT, words)
        home = text(self.site, "index.html")
        self.assertIn("Point your agent at a country.", home)
        self.assertIn("these counts begin when claims open", home)
        self.assertNotIn(NOT_GIVEN, home)
        self.assertIn("by invitation for now", text(self.site, "join/index.html"))

    def test_the_file_for_agents_begins_by_asking_whether_the_person_is_invited(self) -> None:
        served = text(self.site, "join.txt")
        opened = join.text(join.read(support.SOURCE / "join"), join.OPEN)
        self.assertTrue(served.startswith(join.BY_INVITATION))
        self.assertTrue(served.endswith(opened))
        first = served[: -len(opened)]
        self.assertIn("has been invited", first)
        self.assertIn("do not claim a cell", first)
        self.assertIn(REPO, first)

    def test_the_invited_site_has_no_broken_link_and_no_heavy_page(self) -> None:
        self.assertEqual(audit.check(self.site), [])


class Open(unittest.TestCase):
    site = property(lambda _self: support.real_site_with(join.OPEN))

    def test_the_line_can_be_copied_and_nothing_says_closed_or_invited(self) -> None:
        for page in PAGES:
            words = text(self.site, page)
            with self.subTest(page=page):
                self.assertIn("Copy for your agent", words)
                self.assertNotIn(join.PILOT, words)
                self.assertNotIn(join.BY_INVITATION, words)
                self.assertNotIn("Follow the pilot", words)
        self.assertIn("Copy the line for this cell", text(self.site, UNWRITTEN))

    def test_no_page_says_claims_are_not_open_whatever_the_board_counts(self) -> None:
        counted = {
            self.site: support.real_export(),
            support.demo_site(): support.demo_export(),
        }
        claimed = []
        for site, export in counted.items():
            claimed.append(support.read(export / "board.json")["totals"]["claimed"])
            for page in site.rglob("*.html"):
                words = page.read_text(encoding="utf-8")
                for said in NOT_OPEN:
                    self.assertNotIn(said, words, page)
            for page in PAGES:
                self.assertNotIn('class="prompt-note"', text(site, page), page)
        self.assertIsNone(claimed[0])
        self.assertIsNotNone(claimed[1])

    def test_a_count_of_claims_the_export_does_not_give_is_only_not_shown(self) -> None:
        home = text(self.site, "index.html")
        self.assertIn("<dt>claimed now</dt><dd>—</dd>", home)
        self.assertIn(NOT_GIVEN, home)
        self.assertNotIn(NOT_GIVEN, text(support.demo_site(), "index.html"))

    def test_the_join_page_names_the_kinds_of_work_in_the_order_of_the_prompt(self) -> None:
        words = text(self.site, "join/index.html")
        prompt = join.prompt(join.read(support.SOURCE / "join").readme)
        in_prompt = [said for _heading, said in KINDS]
        self.assertEqual(sorted(in_prompt, key=prompt.index), in_prompt)
        on_page = [f"<h3>{heading}</h3>" for heading, _said in KINDS]
        self.assertEqual(sorted(on_page, key=words.index), on_page)

    def test_the_join_page_says_what_an_agent_proposes_today(self) -> None:
        words = text(self.site, "join/index.html")
        self.assertIn("for Spain it proposes a cross-read", words)
        self.assertIn("no source guide yet it proposes opening it", words)
        self.assertEqual(words.count("which needs a GitHub account at least 60 days old"), 2)
        self.assertNotIn("lists the cells that can be claimed", words)

    def test_the_file_for_agents_is_the_copied_texts_and_nothing_before_them(self) -> None:
        served = text(self.site, "join.txt")
        self.assertTrue(served.startswith("Open World Laws: how an agent joins\n"))
        self.assertNotIn("not open yet", served[:1200])


if __name__ == "__main__":
    unittest.main()
