"""Tests for the question a scheduled deploy asks first: is the live site behind?"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import support
from sitelib import build, fetch, live

SITE = "https://site.example"
DATA = "https://data.example"
OTHER = "a1b2c3d4e5" * 4


class Web:
    """A made-up web: the live site is a built folder, and the data's address an export folder."""

    def __init__(self, site: Path, data: Path | None = None) -> None:
        self.roots = {SITE: site} | ({DATA: data} if data is not None else {})
        self.asked: list[str] = []
        self.status: dict[str, int] = {}
        self.silent: set[str] = set()

    def get(self, url: str, most: int) -> fetch.Answer:
        self.asked.append(url)
        if url in self.silent:
            raise fetch.FetchError(f"{url} gave no answer: made up")
        if url in self.status:
            return fetch.Answer(self.status[url], b"")
        for base, folder in self.roots.items():
            if url.startswith(base + "/"):
                file = folder / url[len(base) + 1 :]
                if file.is_file():
                    return fetch.Answer(200, file.read_bytes()[: most + 1])
                return fetch.Answer(404, b"")
        raise AssertionError(f"asked for {url}, which is at neither address")


def with_file(name: str, text: str) -> Path:
    folder = Path(tempfile.mkdtemp(dir=support.scratch()))
    (folder / name).write_text(text, encoding="utf-8")
    return folder


class Stamp(unittest.TestCase):
    def test_a_site_built_at_a_commit_names_it(self) -> None:
        stamp = support.read(support.real_site() / build.BUILT)
        self.assertEqual(stamp["commit"], support.COMMIT)

    def test_a_site_built_without_one_holds_no_such_file(self) -> None:
        self.assertFalse((support.demo_site() / build.BUILT).exists())
        self.assertFalse((support.real_site_with("open") / build.BUILT).exists())

    def test_what_is_not_a_commit_s_hash_is_refused(self) -> None:
        for commit in ("main", "", support.COMMIT[:7], support.COMMIT.upper(), f"{OTHER}\n"):
            with self.subTest(commit=commit), self.assertRaises(build.BuildError):
                build.built_from(commit, {})


class Behind(unittest.TestCase):
    def test_a_site_built_from_this_commit_and_this_board_is_not_behind(self) -> None:
        web = Web(support.real_site(), support.real_export())
        self.assertIsNone(live.behind(SITE, support.COMMIT, DATA, web.get))
        self.assertEqual(
            web.asked,
            [f"{SITE}/built.json", f"{DATA}/board.json", f"{SITE}/data/board.json"],
        )
        self.assertIsNone(live.behind(SITE + "/", support.COMMIT, DATA + "/", web.get))

    def test_a_site_built_from_another_commit_is_behind_and_no_board_is_read(self) -> None:
        web = Web(support.real_site(), support.real_export())
        why = live.behind(SITE, OTHER, DATA, web.get)
        self.assertIn(support.COMMIT, why or "")
        self.assertIn(OTHER, why or "")
        self.assertEqual(web.asked, [f"{SITE}/built.json"])

    def test_a_site_that_names_no_commit_is_behind(self) -> None:
        web = Web(support.demo_site(), support.demo_export())
        self.assertIn("status 404", live.behind(SITE, support.COMMIT, DATA, web.get) or "")
        for text in ("<!doctype html>", "[]", '{"commit": null}', "x" * (live.SMALL + 1)):
            web = Web(with_file(build.BUILT, text))
            with self.subTest(text=text[:20]):
                self.assertIsNotNone(live.behind(SITE, support.COMMIT, None, web.get))

    def test_another_board_at_the_data_s_address_is_behind(self) -> None:
        board = support.read(support.real_export() / "board.json")
        board["generated_at"] = "2031-01-02T03:04:05Z"
        web = Web(support.real_site(), with_file("board.json", json.dumps(board)))
        self.assertIn("is not the board", live.behind(SITE, support.COMMIT, DATA, web.get) or "")

    def test_without_an_address_for_the_data_only_the_commit_is_compared(self) -> None:
        web = Web(support.real_site())
        self.assertIsNone(live.behind(SITE, support.COMMIT, None, web.get))
        self.assertIsNone(live.behind(SITE, support.COMMIT, "", web.get))
        self.assertIsNotNone(live.behind(SITE, OTHER, None, web.get))
        self.assertEqual(set(web.asked), {f"{SITE}/built.json"})

    def test_a_file_that_cannot_be_read_counts_as_behind(self) -> None:
        for url in (f"{SITE}/built.json", f"{DATA}/board.json", f"{SITE}/data/board.json"):
            web = Web(support.real_site(), support.real_export())
            web.status[url] = 503
            with self.subTest(url=url, how="status"):
                self.assertIn("503", live.behind(SITE, support.COMMIT, DATA, web.get) or "")
            web = Web(support.real_site(), support.real_export())
            web.silent.add(url)
            with self.subTest(url=url, how="silent"):
                self.assertIn("no answer", live.behind(SITE, support.COMMIT, DATA, web.get) or "")


if __name__ == "__main__":
    unittest.main()
