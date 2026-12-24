"""Tests for finding and fetching the newest audits, against a made-up address."""

from __future__ import annotations

import http.client
import io
import re
import tempfile
import unittest
import urllib.parse
import urllib.request
from pathlib import Path

import audit as audits
import support
from sitelib import build, health, live, releases
from sitelib.fetch import Answer, FetchError

REPO = "owner/audits"
FEED = f"https://github.com/{REPO}/releases.atom"
TAG = health.read(audits.AUDITS / "ES").tag.name
PAGE = 10


class GitHub:
    """A made-up GitHub: a feed of tags, newest first, and the files of the fixture's release."""

    def __init__(self, *tags: str) -> None:
        self.tags = tags or (TAG,)
        self.files = {
            name: (audits.AUDITS / "ES" / name).read_bytes() for name in releases.MOST_BYTES
        }
        self.status: dict[str, int] = {}
        self.of_tag: dict[str, int] = {}
        """The status that every file of a tag is answered with, where it is not 200."""
        self.asked: list[str] = []

    def get(self, url: str, most: int) -> Answer:
        self.asked.append(url)
        parts = urllib.parse.urlsplit(url)
        name = parts.path.rsplit("/", 1)[1]
        if name in self.status:
            return Answer(self.status[name], b"")
        if name == "releases.atom":
            after = urllib.parse.parse_qs(parts.query).get("after")
            start = self.tags.index(after[0]) + 1 if after else 0
            entries = "".join(
                f'<entry><link href="https://github.com/{REPO}/releases/tag/{tag}"/></entry>'
                for tag in self.tags[start : start + PAGE]
            )
            feed = f'<feed xmlns="http://www.w3.org/2005/Atom">{entries}</feed>'
            return Answer(200, feed.encode())
        tag = parts.path.rsplit("/", 2)[1]
        if tag in self.of_tag:
            return Answer(self.of_tag[tag], b"")
        return Answer(200, self.files[name][: most + 1])


def folder() -> Path:
    return Path(tempfile.mkdtemp(dir=support.scratch())) / "audits"


class Newest(unittest.TestCase):
    def test_the_highest_run_of_each_place_is_taken_from_every_page(self) -> None:
        many = [f"PT-2027-02-{day:02d}-{day}" for day in range(1, 28)]
        hub = GitHub(
            "v1", "ES-2027-01-02-9", "ES-2027-01-02-11", "ZZ-2027-01-02-3", *many, "FR-2020-01-01-1"
        )
        found = {place: tag.name for place, tag in releases.newest(REPO, hub.get).items()}
        self.assertEqual(
            found,
            {"ES": "ES-2027-01-02-11", "FR": "FR-2020-01-01-1", "PT": "PT-2027-02-27-27"},
        )
        self.assertEqual(hub.asked[0], FEED)

    def test_a_tag_without_a_release_gives_way_to_the_newest_that_has_one(self) -> None:
        running, failed = "ES-2027-01-03-13", "ES-2027-01-02-12"
        hub = GitHub(running, failed, TAG, "ES-2026-01-01-1", "PT-2027-01-03-14")
        hub.of_tag = {running: 404, failed: 404, "PT-2027-01-03-14": 404}
        found = releases.newest(REPO, hub.get)
        self.assertEqual({place: tag.name for place, tag in found.items()}, {"ES": TAG})
        out = folder()
        self.assertEqual(health.tags(releases.fetch(REPO, out, hub.get)), {"ES": TAG})
        self.assertFalse(any("ES-2026-01-01-1" in url for url in hub.asked))

    def test_a_place_none_of_whose_tags_has_a_release_is_not_audited(self) -> None:
        hub = GitHub("ES-2027-01-03-13", TAG)
        hub.of_tag = {"ES-2027-01-03-13": 404, TAG: 404}
        self.assertEqual(releases.newest(REPO, hub.get), {})
        self.assertEqual(releases.fetch(REPO, folder(), hub.get), {})

    def test_another_failure_on_the_newest_tag_is_an_error(self) -> None:
        hub = GitHub("ES-2027-01-03-13", TAG)
        hub.of_tag = {"ES-2027-01-03-13": 500}
        with self.assertRaisesRegex(FetchError, "ES-2027-01-03-13/.* status 500"):
            releases.newest(REPO, hub.get)
        out = folder()
        with self.assertRaisesRegex(FetchError, "status 500"):
            releases.fetch(REPO, out, hub.get)
        self.assertFalse(out.exists())

    def test_a_feed_that_cannot_be_read_or_never_ends_is_refused(self) -> None:
        for text in ("<feed", "<!DOCTYPE x><feed/>"):
            with self.assertRaisesRegex(FetchError, "not a feed"):
                releases.newest(REPO, lambda _url, _most, text=text: Answer(200, text.encode()))  # type: ignore[misc]
        with self.assertRaisesRegex(FetchError, "not the name"):
            releases.newest("https://elsewhere.example", GitHub().get)
        hub = GitHub()
        hub.status["releases.atom"] = 429
        with self.assertRaisesRegex(FetchError, "status 429"):
            releases.newest(REPO, hub.get)


class Fetch(unittest.TestCase):
    def refused(self, hub: GitHub, why: str) -> None:
        out = folder()
        with self.assertRaisesRegex(FetchError, why):
            releases.fetch(REPO, out, hub.get)
        self.assertEqual(list(out.parent.iterdir()), [])

    def test_the_files_are_written_as_they_were_read(self) -> None:
        hub, out = GitHub(), folder()
        fetched = releases.fetch(REPO, out, hub.get)
        self.assertEqual(health.tags(fetched), {"ES": TAG})
        self.assertEqual(health.tags(health.load(out)), {"ES": TAG})
        for name, body in hub.files.items():
            self.assertEqual((out / "ES" / name).read_bytes(), body)

    def test_an_audit_that_is_not_whole_is_refused_and_leaves_no_folder(self) -> None:
        hub = GitHub()
        hub.status[health.FINDINGS] = 404
        self.refused(hub, "status 404")
        hub = GitHub()
        hub.files[health.FINDINGS] = hub.files[health.FINDINGS].split(b"\n", 1)[1]
        self.refused(hub, "disagree")
        hub = GitHub()
        hub.files[health.SUMMARY] = b" " * (releases.MOST_BYTES[health.SUMMARY] + 1)
        self.refused(hub, "is over")
        self.refused(GitHub(re.sub("^ES", "PT", TAG)), "holds the audit of ES")

    def test_a_redirect_is_followed_to_the_host_of_the_files_alone(self) -> None:
        asked = urllib.request.Request("https://github.com/a")
        handler, headers = releases.OnlyToFiles(), http.client.HTTPMessage()
        for url, followed in (
            ("https://release-assets.githubusercontent.com/x", True),
            ("http://release-assets.githubusercontent.com/x", False),
            ("https://githubusercontent.com.elsewhere.example/x", False),
        ):
            answer = handler.redirect_request(asked, io.BytesIO(), 302, "Found", headers, url)
            self.assertEqual(answer is not None, followed, url)


class Behind(unittest.TestCase):
    def asked(self, hub: GitHub) -> str | None:
        def site(url: str, _most: int) -> Answer:
            path = url.removeprefix("https://site.example/")
            return Answer(200, (support.real_site() / path).read_bytes())

        return live.behind(
            "https://site.example", support.COMMIT, None, site, audits=REPO, feed=hub.get
        )

    def test_a_newer_audit_is_noticed_and_the_same_one_is_not(self) -> None:
        self.assertEqual(support.read(support.real_site() / build.BUILT)["audits"], {"ES": TAG})
        self.assertIsNone(self.asked(GitHub()))
        self.assertIn("ES-2027-01-01-99", self.asked(GitHub("ES-2027-01-01-99", TAG)) or "")
        self.assertIn("PT-2027-01-01-99", self.asked(GitHub("PT-2027-01-01-99", TAG)) or "")

    def test_a_tag_without_a_release_does_not_put_the_site_behind(self) -> None:
        hub = GitHub("ES-2027-01-01-99", TAG)
        hub.of_tag = {"ES-2027-01-01-99": 404}
        self.assertIsNone(self.asked(hub))
        hub.of_tag = {"ES-2027-01-01-99": 500}
        self.assertIn("500", self.asked(hub) or "")

    def test_a_feed_that_gives_no_answer_counts_as_behind(self) -> None:
        hub = GitHub()
        hub.status["releases.atom"] = 503
        self.assertIn("503", self.asked(hub) or "")


if __name__ == "__main__":
    unittest.main()
