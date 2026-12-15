"""Tests for fetching an export, against a made-up address that takes no network."""

from __future__ import annotations

import json
import tempfile
import unittest
import urllib.parse
from collections.abc import Callable
from pathlib import Path
from typing import Any

import support
from sitelib import audit, build, dots, export, fetch
from sitelib.pages import cell as cells

URL = "https://data.example"
BOARD = "board.json"
OTHER_COMMIT = "0123456789abcdef0123456789abcdef01234567"
OTHER_TIME = "2031-01-02T03:04:05Z"


class Address:
    """A made-up address: it serves the files it holds, and keeps what it was asked for.

    Each time the fetch waits, the address takes the next of the changes it was
    given, as a bucket does whose upload goes on.
    """

    def __init__(self, folder: Path) -> None:
        self.files = {
            path.relative_to(folder).as_posix(): path.read_bytes()
            for path in support.data_files(folder)
        }
        self.status: dict[str, int] = {}
        self.asked: list[str] = []
        self.waited: list[float] = []
        self.later: list[dict[str, bytes]] = []
        self.said: list[str] = []

    def get(self, url: str, most: int) -> fetch.Answer:
        if not url.startswith(URL + "/"):
            raise AssertionError(f"asked for {url}, which is not at the address")
        path = urllib.parse.unquote(url[len(URL) + 1 :])
        self.asked.append(path)
        if path in self.status:
            return fetch.Answer(self.status[path], b"")
        body = self.files.get(path)
        if body is None:
            return fetch.Answer(404, b"<!doctype html><title>Not found</title>")
        return fetch.Answer(200, body[: most + 1])

    def wait(self, seconds: float) -> None:
        self.waited.append(seconds)
        if self.later:
            self.files.update(self.later.pop(0))

    def change(self, path: str, how: Callable[[dict[str, Any]], None]) -> None:
        data = json.loads(self.files[path])
        how(data)
        self.files[path] = json.dumps(data).encode()

    def first(self) -> str:
        """Return the first file the board lists."""
        (_, path), *_ = fetch.listed(json.loads(self.files[BOARD]))
        return path

    def taken(self, most: int = fetch.MOST_BYTES) -> tuple[fetch.Fetched, Path]:
        out = Path(tempfile.mkdtemp(dir=support.scratch())) / "export"
        return fetch.fetch(URL, out, self.get, self.wait, self.said.append, most), out

    def refused(self, test: unittest.TestCase, why: str, most: int = fetch.MOST_BYTES) -> None:
        """Fetch, and hold that the export is refused for a reason and leaves no folder."""
        out = Path(tempfile.mkdtemp(dir=support.scratch())) / "export"
        with test.assertRaisesRegex(fetch.FetchError, why):
            fetch.fetch(URL, out, self.get, self.wait, self.said.append, most)
        test.assertEqual(list(out.parent.iterdir()), [])


def real() -> Address:
    return Address(support.real_export())


def of_the_next_export(body: bytes) -> bytes:
    """Return a file as the next export would write it: another commit, at another time."""
    data = json.loads(body)
    data["built_from"]["commit"] = OTHER_COMMIT
    data["generated_at"] = OTHER_TIME
    return json.dumps(data).encode()


class Whole(unittest.TestCase):
    def test_the_board_and_what_it_lists_are_fetched_byte_for_byte(self) -> None:
        address = real()
        address.files["cells/ES/a-cell-that-was-reverted.json"] = b"{}"
        address.files["points.json"] = b"{}"
        fetched, out = address.taken()
        folder = support.real_export()
        wanted = {path.relative_to(folder).as_posix() for path in support.data_files(folder)}
        self.assertEqual({path.relative_to(out).as_posix() for path in out.rglob("*.json")}, wanted)
        for name in wanted:
            self.assertEqual((out / name).read_bytes(), (folder / name).read_bytes(), name)
        self.assertEqual(address.asked[0], BOARD)
        self.assertEqual(sorted(address.asked), sorted(wanted))
        self.assertEqual(address.waited, [])
        board = support.read(folder / BOARD)
        self.assertEqual(fetched.folder, out)
        self.assertEqual(fetched.files, len(wanted))
        self.assertEqual(fetched.cells, len(export.load(out).cells))
        self.assertEqual(fetched.size, sum(len(address.files[name]) for name in wanted))
        self.assertIn(board["built_from"]["commit"], fetched.describe())
        self.assertIn(board["generated_at"], fetched.describe())

    def test_an_export_whose_source_names_who_asked_for_its_text_is_taken_and_built(self) -> None:
        """A deploy fetches, then builds. The contract gained the key after the fixture."""
        address = real()
        board = json.loads(address.files[BOARD])
        path = next(p for _, p in fetch.listed(board) if p.startswith("cells/ES/"))
        asked = {"account_id": 9000000001, "login": "an-account-that-asked"}
        address.change(path, lambda data: data["sources"][0].update(requested_by=asked))
        _, out = address.taken()
        self.assertEqual(address.waited, [])
        self.assertEqual((out / path).read_bytes(), address.files[path])
        cell = support.read(out / path)
        self.assertEqual(cell["sources"][0]["requested_by"], asked)
        site = out.parent / "site"
        build.build(out, support.SOURCE, site, support.BASE_URL)
        jurisdiction, _, topic = cell["cell"].partition(":")
        page = site / "cells" / jurisdiction / topic / "index.html"
        self.assertTrue(page.is_file())
        self.assertEqual(audit.check(site), [])
        self.assertEqual((site / "data" / path).read_bytes(), address.files[path])
        same = support.real_site_with("closed") / "cells" / jurisdiction / topic / "index.html"
        self.assertEqual(page.read_bytes(), same.read_bytes())

    def test_an_export_that_says_what_each_level_rests_on_is_taken_and_built(self) -> None:
        """The contracts gained `rests_on` and `raises` after the fixture was written.

        The export is the fixture's as an export that knows the keys writes it:
        every cell says what its level rests on, and one of Spain's cells is at
        L2 on the dual-model reading it lists.
        """
        address = real()
        board = json.loads(address.files[BOARD])
        read = [
            path
            for _, path in fetch.listed(board)
            if path.startswith("cells/ES/")
            and [r["kind"] for r in json.loads(address.files[path])["reviews"]] == ["dual-model"]
        ]
        path = read[0]
        raised = json.loads(address.files[path])
        who = {"account_id": 9000000002, "login": "a-maintainer"}
        entry = {
            "role": "author",
            "account": who,
            "revision": 1,
            "commit": OTHER_COMMIT,
            "agent": None,
            "model": "example-model-a",
            "date": "2026-12-11",
            "withdrawn": None,
        }
        second = {**entry, "role": "second-model", "model": "example-model-b", "raises": True}
        level = {"rests_on": "dual-model", "done": True, "marks": ["provisional", "dual-model"]}

        def keyed(data: dict[str, Any]) -> None:
            for place in data.get("jurisdictions", []):
                for cell in place["cells"]:
                    cell["rests_on"] = None
                    if cell["cell"] == raised["cell"]:
                        cell.update(level, state="L2", since="2026-12-11")
            for row in data.get("rows", []):
                row["trust"]["rests_on"] = None
                if row["cell"] == raised["cell"]:
                    row["trust"].update(level, level="L2", revision=1)
            if "trust" in data:
                data["trust"]["rests_on"] = None
            if data.get("cell") == raised["cell"]:
                data["trust"].update(level, level="L2", revision=1)
                data["contributors"] = [entry, second]

        for name in list(address.files):
            address.change(name, keyed)
        _, out = address.taken()
        self.assertEqual(address.waited, [])
        for name in address.files:
            self.assertEqual((out / name).read_bytes(), address.files[name], name)
        site = out.parent / "site"
        build.build(out, support.SOURCE, site, support.BASE_URL)
        self.assertEqual(audit.check(site), [])
        jurisdiction, _, topic = raised["cell"].partition(":")
        page = (site / "cells" / jurisdiction / topic / "index.html").read_text(encoding="utf-8")
        self.assertIn(dots.STATE_LABELS["L2"], page)
        self.assertIn(cells.READ_TWICE, page)
        self.assertIn(cells.BY_A_MODEL, page)
        self.assertIn(f"{cells.MODEL_READ} {cells.RAISED}", page)
        place = (site / "jurisdictions" / jurisdiction / "index.html").read_text(encoding="utf-8")
        self.assertEqual(place.count(dots.RESTS_LABELS["dual-model"]), 1)
        other = read[1].removeprefix("cells/").removesuffix(".json")
        page = (site / "cells" / other / "index.html").read_text(encoding="utf-8")
        self.assertIn(dots.STATE_LABELS["merged"], page)
        self.assertIn(f"{cells.MODEL_READ}</li>", page)
        self.assertNotIn(cells.RAISED, page)

    def test_every_file_of_the_fixture_is_of_one_export(self) -> None:
        address = real()
        board = json.loads(address.files[BOARD])
        for name, body in address.files.items():
            data = json.loads(body)
            self.assertEqual(data["built_from"], board["built_from"], name)
            self.assertEqual(data["generated_at"], board["generated_at"], name)

    def test_an_address_is_asked_over_https_only_and_a_folder_must_be_empty(self) -> None:
        out = Path(tempfile.mkdtemp(dir=support.scratch()))
        for url in ("http://data.example", "data.example", "file:///tmp/export"):
            with self.subTest(url=url), self.assertRaisesRegex(fetch.FetchError, "https://"):
                fetch.fetch(url, out / "export", real().get)
            with self.subTest(url=url), self.assertRaisesRegex(fetch.FetchError, "https://"):
                fetch.get(url, 10)
        (out / "a-file").write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(fetch.FetchError, "not empty"):
            fetch.fetch(URL, out, real().get)

    def test_a_path_that_would_leave_the_folder_is_refused(self) -> None:
        for cell in ("ES:../../outside", "ES:/etc/passwd", "../ES:topic", "ES:.hidden"):
            board = {
                "jurisdictions": [{"cells": [{"cell": cell, "state": "merged"}]}],
                "topics": [],
            }
            with self.subTest(cell=cell), self.assertRaisesRegex(fetch.FetchError, "no path"):
                fetch.listed(board)


class WhileAnUploadRuns(unittest.TestCase):
    def test_a_fetch_that_meets_two_exports_starts_again_and_takes_the_new_one(self) -> None:
        address = real()
        new = {name: of_the_next_export(body) for name, body in address.files.items()}
        address.later = [{name: body for name, body in new.items() if name != BOARD}]
        address.files[BOARD] = new[BOARD]
        fetched, out = address.taken()
        self.assertEqual(address.waited, [fetch.WAIT])
        self.assertEqual(address.asked.count(BOARD), 2)
        self.assertIn("another export", address.said[0])
        self.assertEqual(fetched.built_from["commit"], OTHER_COMMIT)
        for name, body in new.items():
            self.assertEqual((out / name).read_bytes(), body, name)

    def test_a_listed_file_that_is_not_there_yet_is_waited_for(self) -> None:
        address = real()
        first = address.first()
        address.later = [{}, {first: address.files.pop(first)}]
        address.taken()
        self.assertEqual(address.waited, [fetch.WAIT, fetch.WAIT])
        self.assertIn("not there", address.said[0])

    def test_two_exports_that_stay_are_refused(self) -> None:
        address = real()
        first = address.first()
        address.files[first] = of_the_next_export(address.files[first])
        address.refused(self, f"{first} is of another export than the board.*{fetch.TRIES} times")
        self.assertEqual(address.waited, [fetch.WAIT] * (fetch.TRIES - 1))

    def test_a_file_of_another_time_at_the_same_commit_is_of_another_export(self) -> None:
        address = real()
        address.change(address.first(), lambda data: data.update(generated_at=OTHER_TIME))
        address.refused(self, "its generated_at is")

    def test_a_listed_file_that_never_comes_is_refused(self) -> None:
        address = real()
        del address.files[address.first()]
        address.refused(self, "is listed by the board, and is not there")
        self.assertEqual(len(address.waited), fetch.TRIES - 1)


class Refused(unittest.TestCase):
    def refused_at_once(self, address: Address, why: str, most: int = fetch.MOST_BYTES) -> None:
        address.refused(self, why, most)
        self.assertEqual(address.waited, [])

    def test_an_address_with_no_board(self) -> None:
        address = real()
        del address.files[BOARD]
        self.refused_at_once(address, "holds no export")

    def test_a_file_over_the_size(self) -> None:
        address = real()
        self.refused_at_once(address, "board.json is over 1000 bytes", most=1000)
        most = len(address.files[BOARD])
        first = address.first()
        address.files[first] += b" " * most
        self.refused_at_once(address, f"{first} is over {most} bytes", most=most)

    def test_a_file_that_breaks_its_contract(self) -> None:
        address = real()
        first = address.first()
        address.change(first, lambda data: data.pop("reviews"))
        self.refused_at_once(address, f"{first} breaks the contract cell/1: reviews")
        address = real()
        address.change(BOARD, lambda data: data["totals"].update(left="many"))
        self.refused_at_once(address, "board.json breaks the contract board/1")
        self.assertEqual(address.asked, [BOARD])

    def test_a_board_that_is_another_kind_of_file(self) -> None:
        address = real()
        address.files[BOARD] = address.files[address.first()]
        self.refused_at_once(address, "board.json breaks the contract board/1")

    def test_an_answer_that_is_not_json_or_not_an_object(self) -> None:
        for body in (b"<!doctype html><title>Sign in</title>", b"[]", b"\xff\xfe"):
            address = real()
            address.files[address.first()] = body
            with self.subTest(body=body):
                self.refused_at_once(address, "JSON")

    def test_an_answer_with_another_status(self) -> None:
        for status in (301, 403, 500):
            address = real()
            address.status[address.first()] = status
            with self.subTest(status=status):
                self.refused_at_once(address, f"answered with the status {status}")

    def test_made_up_data(self) -> None:
        self.refused_at_once(Address(support.demo_export()), "says it is made up")

    def test_a_file_that_holds_another_cell_than_its_path_names(self) -> None:
        address = real()
        (_, first), (_, second), *_ = fetch.listed(json.loads(address.files[BOARD]))
        address.files[first] = address.files[second]
        self.refused_at_once(address, f"{first} holds what belongs at {second}")


if __name__ == "__main__":
    unittest.main()
