"""Tests for `/join.txt`: it is the laws repository's own words, and a changed copy is refused."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

import support
from sitelib import join

FOLDER = support.SOURCE / "join"
README = (
    "# T\n\n### With an AI agent\n\nGive it this:\n\n"
    "```text\nline one\n\nline two\n```\n\n## Next\n"
)


class Copies(unittest.TestCase):
    def test_the_copies_are_the_files_the_record_names(self) -> None:
        source = join.read(FOLDER)
        self.assertEqual(source.repo, "lefttocodify/open-world-laws")
        self.assertRegex(source.commit, r"^[0-9a-f]{40}$")
        self.assertIn("# Rules for agents", source.agents)

    def test_a_changed_copy_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            folder = Path(scratch) / "join"
            shutil.copytree(FOLDER, folder)
            copy = folder / join.FILES["AGENTS.md"]
            copy.write_text(
                copy.read_text(encoding="utf-8") + "\nOne more rule.\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(join.JoinError, "refresh_join.py"):
                join.read(folder)

    def test_a_missing_copy_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as scratch, self.assertRaises(join.JoinError):
            join.read(Path(scratch))


class Prompt(unittest.TestCase):
    def test_the_prompt_is_the_block_under_the_readme_s_heading(self) -> None:
        self.assertEqual(join.prompt(README), "line one\n\nline two")

    def test_a_readme_without_the_heading_or_the_block_is_refused(self) -> None:
        for readme in ("# T\n\n```text\nx\n```\n", "### With an AI agent\n\nno block\n\n## Next\n"):
            with self.assertRaises(join.JoinError):
                join.prompt(readme)
        moved = "### With an AI agent\n\n## Next\n\n```text\nx\n```\n"
        with self.assertRaises(join.JoinError):
            join.prompt(moved)

    def test_the_real_prompt_names_the_repository_and_its_rules(self) -> None:
        prompt = join.prompt(join.read(FOLDER).readme)
        self.assertTrue(prompt.startswith("Help me contribute to Open World Laws"))
        self.assertIn("read AGENTS.md in full", prompt)
        self.assertIn("The place I want to work on: <jurisdiction>.", prompt)


class Text(unittest.TestCase):
    def test_the_file_holds_the_prompt_and_the_rules_without_change(self) -> None:
        source = join.read(FOLDER)
        text = join.text(source, join.OPEN)
        self.assertIn(join.prompt(source.readme), text)
        self.assertTrue(text.endswith(source.agents))
        self.assertIn(source.commit, text)
        added = (
            text[: text.index(join.prompt(source.readme))]
            + text[
                text.index(join.prompt(source.readme)) + len(join.prompt(source.readme)) : -len(
                    source.agents
                )
            ]
        )
        self.assertLess(len(added), 1500)

    def test_an_agent_whose_person_named_no_place_is_not_told_to_ask_for_one(self) -> None:
        """The prompt proposes work that needs no place, such as a cross-read."""
        source = join.read(FOLDER)
        self.assertIn("propose the first of these that is open to me", join.prompt(source.readme))
        head = join.text(source, join.OPEN).partition(join.prompt(source.readme))[0]
        self.assertIn("propose the work as its step 2 says", head)
        self.assertNotIn("ask them which jurisdiction", head)

    def test_both_sites_serve_it_and_the_line_names_it(self) -> None:
        source = join.read(FOLDER)
        for site, joining in ((support.real_site(), join.CLOSED), (support.demo_site(), join.OPEN)):
            served = (site / "join.txt").read_text(encoding="utf-8")
            self.assertEqual(served, join.text(source, joining))
            home = (site / "index.html").read_text(encoding="utf-8")
            self.assertIn(f"Read {support.BASE_URL}/join.txt and follow it.", home)
            page = (site / "join" / "index.html").read_text(encoding="utf-8")
            self.assertIn('href="../join.txt"', page)
            self.assertIn(f"Read {support.BASE_URL}/join.txt and follow it.", page)


class Drift(unittest.TestCase):
    def test_copying_again_gives_copies_that_agree_with_the_checkout(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            laws = Path(scratch) / "laws"
            laws.mkdir()
            (laws / "README.md").write_text(README, encoding="utf-8")
            (laws / "AGENTS.md").write_text("# Rules\n", encoding="utf-8")
            folder = Path(scratch) / "join"
            join.refresh(folder, laws, "a/repo", "c" * 40)
            self.assertEqual(join.read(folder).commit, "c" * 40)
            self.assertEqual(join.differences(folder, laws), [])
            (laws / "AGENTS.md").write_text("# Rules\n\n1. A new rule.\n", encoding="utf-8")
            found = join.differences(folder, laws)
            self.assertEqual(len(found), 1)
            self.assertIn("AGENTS.md", found[0])


if __name__ == "__main__":
    unittest.main()
