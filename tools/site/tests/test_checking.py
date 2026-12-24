"""Tests of the audit on the home page, and of whether its findings can be checked."""

from __future__ import annotations

import contextlib
import functools
import io
import unittest
from pathlib import Path

import build_site
import support
from sitelib import audit, build, checking, health, values
from sitelib.pages import home, statutes

PAGES = ("index.html", "jurisdictions/ES/statute-health/index.html")
"""The pages that invite a visitor to check findings."""


def text(site: Path, page: str) -> str:
    return (site / page).read_text(encoding="utf-8")


def spain() -> health.Audit:
    return health.load(support.AUDITS)["ES"]


@functools.cache
def opened() -> Path:
    out = support.scratch() / "real-site-checking"
    build.build(
        support.real_export(),
        support.SOURCE,
        out,
        support.BASE_URL,
        audits=support.AUDITS,
        checking=checking.OPEN,
    )
    return out


class Closed(unittest.TestCase):
    def test_a_site_is_closed_unless_told_and_gives_no_line(self) -> None:
        for page in PAGES:
            words = text(support.real_site(), page)
            self.assertIn(checking.SOON, words, page)
            self.assertNotIn(checking.GUIDE, words, page)
            self.assertNotIn("data-copy", words, page)
        self.assertIn(
            "will earn points, fewer than a cell, on ", text(support.real_site(), PAGES[0])
        )

    def test_a_state_that_is_neither_is_refused(self) -> None:
        out = support.scratch() / "no-such-checking"
        with self.assertRaisesRegex(build.BuildError, "closed, open"):
            build.build(
                support.real_export(), support.SOURCE, out, support.BASE_URL, checking="invited"
            )
        self.assertFalse(out.exists())
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            build_site.main(["--data", "x", "--out", str(out), "--checking", "soon"])


class Open(unittest.TestCase):
    def test_each_page_gives_one_line_that_leads_to_the_guide(self) -> None:
        guide = f"https://github.com/{spain().repo}/blob/main/{checking.GUIDE}"
        for page in PAGES:
            words = text(opened(), page)
            self.assertEqual(words.count(checking.line(spain())), 1, page)
            self.assertIn(guide, words)
            self.assertNotIn(checking.SOON, words, page)
            self.assertEqual(words.count(" data-copy>"), 1, page)

    def test_the_open_site_has_no_broken_link_and_no_heavy_page(self) -> None:
        self.assertEqual(audit.check(opened()), [])

    def test_nothing_invites_once_every_finding_is_checked(self) -> None:
        done = spain()
        done.summary["findings"]["by_state"][health.CANDIDATE] = 0
        self.assertEqual(checking.invitation(done, checking.OPEN), "")


class Home(unittest.TestCase):
    def test_the_audit_is_the_second_section_with_the_summary_s_numbers(self) -> None:
        page = text(support.real_site(), "index.html")
        after = page.partition('class="hero"')[2].partition("<section ")[2]
        self.assertTrue(after.startswith('class="audit health"'))
        section = after.partition("</section>")[0]
        summary = spain().summary
        for count in (
            summary["collection"]["norms"],
            summary["collection"]["norms_parsed"],
            summary["findings"]["by_state"]["candidate"],
        ):
            self.assertIn(values.number(count), section)
        self.assertIn("findings not checked yet", section)
        self.assertIn(summary["notice"], section)
        self.assertIn(f'href="./{statutes.path_of("ES")}"', section)

    def test_a_site_without_an_audit_has_no_such_section(self) -> None:
        page = home.page(support.site(made_up=False))
        self.assertNotIn('class="audit', page.content)
        self.assertEqual(page.scripts, ("world.js",))


if __name__ == "__main__":
    unittest.main()
