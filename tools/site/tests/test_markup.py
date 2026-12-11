"""Tests for the HTML writer: what is escaped, and what a template may name."""

from __future__ import annotations

import unittest

import support  # noqa: F401  (puts the site's modules on the path)
from sitelib import markdown
from sitelib.markup import Markup, TemplateError, escape, fill, h, web_link


class Elements(unittest.TestCase):
    def test_text_and_attributes_are_escaped(self) -> None:
        element = h("a", "x<y", href="?a=1&b=2", cls="k", data_id="ZZ", hidden=True, title=None)
        self.assertEqual(element, '<a href="?a=1&amp;b=2" class="k" data-id="ZZ" hidden>x&lt;y</a>')

    def test_markup_is_not_escaped_twice(self) -> None:
        self.assertEqual(h("p", h("b", "a&b")), "<p><b>a&amp;b</b></p>")
        self.assertEqual(escape(Markup("<i>")), "<i>")

    def test_a_void_element_has_no_closing_tag(self) -> None:
        self.assertEqual(h("img", src="a.png", alt=""), '<img src="a.png" alt="">')

    def test_none_and_false_children_are_left_out(self) -> None:
        self.assertEqual(h("p", None, False, ["a", [None, "b"]]), "<p>ab</p>")


class Links(unittest.TestCase):
    def test_a_web_address_from_the_data_becomes_a_link(self) -> None:
        self.assertEqual(
            web_link("The page", "https://e.org/a?b=1&c=2", rel="noopener"),
            '<a href="https://e.org/a?b=1&amp;c=2" rel="noopener">The page</a>',
        )
        self.assertIn('href="http://e.org"', web_link("The page", "http://e.org"))

    def test_any_other_target_from_the_data_is_shown_as_text(self) -> None:
        for target in (
            "javascript:alert(1)",
            "JAVASCRIPT:alert(1)",
            " https://e.org",
            "data:text/html,<script>",
            "//e.org",
            "file:///etc/passwd",
            "",
        ):
            with self.subTest(target=target):
                written = web_link("The page", target, cls="more")
                self.assertNotIn("<a", written)
                self.assertNotIn("href", written)
                self.assertNotIn("<script>", written)
                self.assertTrue(written.startswith("<span>The page: "))


class Templates(unittest.TestCase):
    def test_values_are_escaped_and_lists_joined(self) -> None:
        filled = fill("<p>{{ a }} {{b}}</p>", {"a": "<i>", "b": [Markup("<b>x</b>"), "&"]})
        self.assertEqual(filled, "<p>&lt;i&gt; <b>x</b>&amp;</p>")

    def test_a_name_without_a_value_is_refused(self) -> None:
        with self.assertRaises(TemplateError):
            fill("{{ missing }}", {})


class Notes(unittest.TestCase):
    def test_an_author_note_cannot_carry_tags_or_script_links(self) -> None:
        text = "# T\n\nA *b* `c` <script> [l](https://e.org) [m](javascript:x)\n\n- one\n- two\n"
        self.assertEqual(
            markdown.render(text),
            "<h3>T</h3><p>A <em>b</em> <code>c</code> &lt;script&gt; "
            '<a href="https://e.org" rel="nofollow noopener">l</a> [m](javascript:x)</p>'
            "<ul><li>one</li><li>two</li></ul>",
        )


if __name__ == "__main__":
    unittest.main()
