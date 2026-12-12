"""Tests of the page for an address with no page, which the host answers with 404."""

from __future__ import annotations

import html
import re
import unittest

import support
from sitelib import audit, upload
from sitelib.pages import missing

LINK = re.compile(r'(?:href|src)="([^"]*)"')


class Missing(unittest.TestCase):
    def test_both_sites_hold_the_page_where_the_host_looks_for_it(self) -> None:
        self.assertEqual("/" + missing.PATH, upload.NOT_FOUND_PAGE)
        for site in (support.real_site(), support.demo_site()):
            page = (site / missing.PATH).read_text(encoding="utf-8")
            self.assertIn("Nothing is at <em>this address.</em>", page)
            self.assertIn("<title>", page)
            self.assertEqual(audit.read(site / missing.PATH).problems, [])

    def test_every_link_of_it_starts_at_the_root_or_leaves_the_site(self) -> None:
        """The host serves it at any address, where a relative link would lead nowhere."""
        page = (support.real_site() / missing.PATH).read_text(encoding="utf-8")
        links = LINK.findall(page)
        self.assertGreater(len(links), 10)
        for link in links:
            self.assertRegex(link, r"^(/(?!/)|https://|mailto:|#)", link)
        for link in (f"/assets/{support.assets(support.real_site()).name}/site.css", "/about/"):
            self.assertIn(f'"{link}"', page)
        self.assertIn('<a class="more" href="/">See the map</a>', page)

    def test_each_of_its_links_into_the_site_leads_to_a_file(self) -> None:
        site = support.real_site()
        page = (site / missing.PATH).read_text(encoding="utf-8")
        for link in LINK.findall(page):
            if link.startswith("/"):
                target = site / link.lstrip("/")
                self.assertTrue((target / "index.html" if target.is_dir() else target).is_file())

    def test_no_item_of_the_menu_is_marked_as_the_current_one(self) -> None:
        page = (support.real_site() / missing.PATH).read_text(encoding="utf-8")
        self.assertNotIn("aria-current", page)
        self.assertIn("aria-current", support.page(support.real_site(), "about"))

    def test_it_carries_the_notice_and_the_banner_of_made_up_data(self) -> None:
        notice = support.read(support.real_export() / "board.json")["notice"]
        page = (support.real_site() / missing.PATH).read_text(encoding="utf-8")
        self.assertIn(html.escape(notice, quote=True), page)
        made_up = (support.demo_site() / missing.PATH).read_text(encoding="utf-8")
        self.assertIn('class="fixture"', made_up)

    def test_every_other_page_keeps_links_relative_to_itself(self) -> None:
        for path in ("index.html", "about/index.html", "jurisdictions/ES/index.html"):
            page = (support.real_site() / path).read_text(encoding="utf-8")
            for link in LINK.findall(page):
                self.assertFalse(link.startswith("/"), f"{path}: {link}")


if __name__ == "__main__":
    unittest.main()
