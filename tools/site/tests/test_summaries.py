"""Tests of the plain-language summaries of countries: their form, their links and their page.

The data is the real export of the fixture, which holds cells of Spain, and the
summaries are written here, for Spain. The repository's own files are read as well.
"""

from __future__ import annotations

import contextlib
import dataclasses
import io
import tempfile
import unittest
from pathlib import Path

import build_site
import support
from sitelib import build, export, summaries
from sitelib.markup import Markup
from sitelib.pages import jurisdiction

TOPIC = "gov.head-of-state.selection"
CELL = f"ES:{TOPIC}"


def real() -> export.Export:
    return export.load(support.real_export())


def an_article() -> tuple[str, str]:
    """Return an article the topic's rule in force cites, and the day of its wording."""
    return next(iter(summaries.cited(real().cells[CELL])))


def written(topic: str = TOPIC, article: str | None = None) -> str:
    key = article or "@".join(an_article())
    return (
        'title = "How it goes"\nclosing = "What the law says & no more."\n'
        '[[steps]]\ntext = "A first step."\n'
        f'[[steps.links]]\ntopic = "{topic}"\narticles = {{ "{key}" = "The article" }}\n'
    )


class Written(unittest.TestCase):
    """A test that writes the file of a place and loads it."""

    def setUp(self) -> None:
        held = tempfile.TemporaryDirectory()
        self.addCleanup(held.cleanup)
        self.folder = Path(held.name)

    def load(
        self, text: str, place: str = "ES", data: export.Export | None = None
    ) -> tuple[dict[str, summaries.Summary], list[summaries.Warned]]:
        (self.folder / f"{place}.toml").write_text(text, encoding="utf-8")
        return summaries.load(self.folder, data or real())

    def left_out(self, text: str, says: str, place: str = "ES") -> None:
        found, warnings = self.load(text, place)
        self.assertEqual(found, {})
        self.assertEqual([warning.name for warning in warnings], [f"{place}.toml"])
        self.assertRegex(warnings[0].problem, says)


class Links(Written):
    def test_a_summary_whose_links_hold_is_read(self) -> None:
        summed, warnings = self.load(written())
        self.assertEqual(warnings, [])
        found = summed["ES"]
        self.assertEqual(found.title, "How it goes")
        self.assertEqual([step.text for step in found.steps], ["A first step."])

    def test_a_topic_that_is_not_merged_there_leaves_it_out(self) -> None:
        self.left_out(
            written("gov.no-such-topic"),
            r"^step 1: the data has no merged topic gov\.no-such-topic in ES",
        )

    def test_an_article_the_topic_does_not_cite_leaves_it_out(self) -> None:
        self.left_out(written(article="BOE/a999@2020-01-01"), r"step 1: .* does not cite BOE/a999")

    def test_an_article_in_another_wording_leaves_it_out(self) -> None:
        provision, _ = an_article()
        self.left_out(written(article=f"{provision}@1900-01-01"), "does not cite")

    def test_an_article_only_an_earlier_rule_cites_leaves_it_out(self) -> None:
        data = real()
        for cell_id, cell in sorted(data.cells.items()):
            now = summaries.cited(cell)
            gone = [
                (cite["provision"], cite["version"])
                for version in cell["rule"]
                for cite in version["general"]["basis"]
                if (cite["provision"], cite["version"]) not in now
            ]
            if cell_id.startswith("ES:") and gone:
                self.left_out(written(str(cell["topic"]), "@".join(gone[0])), "does not cite")
                return
        self.fail("no cell of Spain in the fixture has an earlier rule with an article of its own")

    def test_one_broken_link_of_two_leaves_the_whole_summary_out(self) -> None:
        second = written("gov.no-such-topic").split("[[steps]]")[1]
        self.left_out(f"{written()}[[steps]]{second}", "^step 2: ")

    def test_a_place_without_a_page_is_left_out(self) -> None:
        self.left_out(written(), "a place that has no page", place="XX")

    def source(self, text: str) -> Path:
        """Return the site's own files, with one summary of Spain and no other."""
        source = self.folder / "site"
        source.mkdir()
        for path in support.SOURCE.iterdir():
            if path.name != "summaries":
                (source / path.name).symlink_to(path)
        (source / "summaries").mkdir()
        (source / "summaries" / "ES.toml").write_text(text, encoding="utf-8")
        return source

    def test_a_broken_link_builds_the_site_without_it_and_warns_in_the_form_of_github(self) -> None:
        source, out = self.source(written("gov.no-such-topic")), self.folder / "out"
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = build_site.main(
                [f"--data={support.real_export()}", f"--source={source}", f"--out={out}"]
            )
        self.assertEqual(code, 0)
        self.assertEqual(
            said.getvalue().splitlines()[0],
            "::warning file=site/summaries/ES.toml,title=Summary left out::ES.toml is left out of "
            "the site: step 1: the data has no merged topic gov.no-such-topic in ES",
        )
        self.assertNotIn("summary-title", support.page(out, "jurisdictions/ES"))

    def test_a_file_of_another_form_fails_the_build(self) -> None:
        source = self.source("title = 1\n")
        with self.assertRaisesRegex(build.BuildError, "must hold closing, steps, title"):
            build.build(support.real_export(), source, self.folder / "out", support.BASE_URL)

    def test_a_warning_is_one_line_whatever_the_file_says(self) -> None:
        line = summaries.Warned("ES.toml", "a\nb 5%").annotation()
        self.assertTrue(line.endswith("a%0Ab 5%25"))


class Form(Written):
    def test_a_file_of_another_form_fails(self) -> None:
        good = written()
        for text, says in (
            ("title = ", "cannot be read as TOML"),
            (good.replace("closing", "ending"), "must hold closing, steps, title"),
            (good.replace('"A first step."', '" "'), "step 1, text must be a text"),
            (good.split("[[steps.links]]", maxsplit=1)[0], "step 1 must hold links, text"),
            (written(article="a56"), "is not a provision, an @ and the day"),
            ('title = "A"\nclosing = "B"\nsteps = []\n', "must be a list that is not empty"),
        ):
            with (
                self.subTest(says=says),
                self.assertRaisesRegex(summaries.SummaryError, says),
            ):
                self.load(text)


class Shown(Written):
    def section(self, text: str) -> Markup:
        site = dataclasses.replace(support.site(made_up=False), summaries=self.load(text)[0])
        return jurisdiction.summary(site, "ES", "../../")

    def test_the_page_shows_the_steps_and_their_links(self) -> None:
        section = self.section(written())
        self.assertIn("How it goes</h2>", section)
        self.assertIn("<p>A first step.</p>", section)
        self.assertIn(f'<a href="../../cells/ES/{TOPIC}/">', section)
        self.assertIn("What the law says &amp; no more.", section)

    def test_an_article_s_link_names_an_id_of_the_topic_s_page(self) -> None:
        section = self.section(written())
        anchor = section.split(f'href="../../cells/ES/{TOPIC}/#')[1].split('"')[0]
        self.assertIn(f'id="{anchor}"', support.page(support.real_site(), f"cells/ES/{TOPIC}"))

    def test_a_place_without_a_summary_shows_nothing(self) -> None:
        self.assertEqual(jurisdiction.summary(support.site(made_up=False), "ES", "../../"), "")
        page = support.page(support.real_site(), "jurisdictions/ES")
        self.assertNotIn("summary-title", page)

    def test_a_place_with_no_merged_topic_in_the_data_shows_nothing(self) -> None:
        self.assertEqual(self.load(written(), place="FR"), ({}, []))

    def test_made_up_data_shows_no_summary(self) -> None:
        self.assertEqual(self.load(written(), data=export.load(support.demo_export())), ({}, []))


class Repository(unittest.TestCase):
    def test_each_file_of_the_repository_has_the_form_of_a_summary(self) -> None:
        files = sorted((support.SOURCE / "summaries").glob("*.toml"))
        self.assertIn("CU", [path.stem for path in files])
        for path in files:
            with self.subTest(path.name):
                self.assertTrue(summaries.read(path).steps)
                self.assertTrue(real().jurisdiction(path.stem)["own_law"])


if __name__ == "__main__":
    unittest.main()
