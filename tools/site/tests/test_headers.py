"""Tests of `_headers`: what the build writes, and that it is read back as it was meant."""

from __future__ import annotations

import re
import unittest

import support
from sitelib import headers


class Written(unittest.TestCase):
    def test_both_sites_hold_the_file_the_module_writes(self) -> None:
        for site in (support.real_site(), support.demo_site()):
            self.assertEqual((site / "_headers").read_text(encoding="utf-8"), headers.text())

    def test_every_answer_carries_the_policy_and_only_versioned_folders_are_kept(self) -> None:
        rules = headers.read(headers.text())
        for path in ("/", "/about/", "/data/board.json", "/assets/abc/site.css", "/join.txt"):
            self.assertEqual(
                headers.sent_with(rules, path, "content-security-policy"), headers.policy()
            )
        for path in ("/assets/abc/site.js", "/fonts/abc/a.woff2"):
            self.assertEqual(headers.sent_with(rules, path, "Cache-Control"), headers.KEPT)
        for path in ("/", "/about/", "/data/board.json", "/join.txt", "/logo.svg", "/assetsx"):
            self.assertIsNone(headers.sent_with(rules, path, "Cache-Control"), path)

    def test_the_policy_allows_the_site_and_no_other_address(self) -> None:
        policy = headers.policy()
        self.assertTrue(policy.startswith("default-src 'none'"))
        self.assertNotIn("http", policy)
        self.assertNotIn("*", policy)
        self.assertNotIn("unsafe-eval", policy)
        self.assertEqual(re.findall(r"[^ ;]*unsafe[^ ;]*", policy), ["'unsafe-inline'"])
        self.assertIn("style-src-attr 'unsafe-inline'", policy)
        self.assertIn("script-src 'self';", policy)

    def test_the_folders_kept_for_long_are_the_versioned_ones_of_the_build(self) -> None:
        site = support.real_site()
        for pattern in headers.VERSIONED:
            folder = site / pattern.strip("/*")
            (version,) = folder.iterdir()
            self.assertTrue(version.is_dir())
            self.assertRegex(version.name, r"^[0-9a-f]{10}$")

    def test_no_page_needs_what_the_policy_forbids(self) -> None:
        inline = re.compile(
            r"<script(?![^>]*\bsrc=)[^>]*>|<style\b|\son[a-z]+=\"|javascript:", re.I
        )
        loaded = re.compile(
            r'<(?:script|link|img|source|iframe)\b[^>]*\b(?:src|href)="(https?:)?//', re.I
        )
        for site in (support.real_site(), support.demo_site()):
            for page in site.rglob("*.html"):
                text = page.read_text(encoding="utf-8")
                self.assertIsNone(inline.search(text), page)
                self.assertIsNone(loaded.search(text), page)


class Reading(unittest.TestCase):
    def test_a_star_stands_for_anything_and_a_plain_path_for_itself(self) -> None:
        rules = headers.read("/a/*\n  X: 1\n/b\n  X: 2\n# a comment\n\n/*.txt\n  X: 3\n")
        self.assertEqual([rule.path for rule in rules], ["/a/*", "/b", "/*.txt"])
        self.assertEqual(headers.sent_with(rules, "/a/b/c", "x"), "1")
        self.assertEqual(headers.sent_with(rules, "/b", "x"), "2")
        self.assertIsNone(headers.sent_with(rules, "/b/c", "x"))
        self.assertEqual(headers.sent_with(rules, "/a/join.txt", "x"), "1, 3")

    def test_what_pages_would_not_read_is_refused(self) -> None:
        for written in ("  X: 1\n", "/*\n  no colon\n", "/*\n  : value\n", "/*\n  X:\n"):
            with self.subTest(written=written), self.assertRaises(headers.HeadersError):
                headers.read(written)
        with self.assertRaises(headers.HeadersError):
            headers.read("/*\n  X: " + "y" * headers.MOST_LINE + "\n")
        with self.assertRaises(headers.HeadersError):
            headers.read(
                "".join(f"/{number}\n  X: y\n" for number in range(headers.MOST_RULES + 1))
            )

    def test_the_file_the_build_writes_is_within_what_pages_takes(self) -> None:
        written = headers.text()
        self.assertLessEqual(len(headers.read(written)), headers.MOST_RULES)
        self.assertLess(max(len(line) for line in written.splitlines()), headers.MOST_LINE)


if __name__ == "__main__":
    unittest.main()
