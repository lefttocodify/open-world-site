"""Tests for reading an audit, and for the tab that shows it."""

from __future__ import annotations

import copy
import json
import re
import shutil
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any

import audit as audits
import support
from sitelib import audit as checks
from sitelib import build, contracts, health, values
from sitelib.pages import statutes

TAB = "jurisdictions/ES/statute-health"


def real() -> health.Audit:
    return health.read(audits.AUDITS / "ES")


def texts() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return the fixture's summary and findings, free to be changed."""
    audit = real()
    return copy.deepcopy(audit.summary), copy.deepcopy(list(audit.findings))


def joined(summary: dict[str, Any], findings: list[dict[str, Any]], tag: str = "") -> health.Audit:
    lines = "".join(json.dumps(finding) + "\n" for finding in findings)
    return health.assembled("owner/name", tag or real().tag.name, json.dumps(summary), lines)


def built(folder: Path) -> Path:
    out = Path(tempfile.mkdtemp(dir=support.scratch())) / "site"
    build.build(support.demo_export(), support.SOURCE, out, support.BASE_URL, audits=folder)
    return out


class Reading(unittest.TestCase):
    def refused(self, why: str, change: Callable[[dict[str, Any], list[Any]], object]) -> None:
        summary, findings = texts()
        change(summary, findings)
        with self.assertRaisesRegex(health.AuditError, why):
            joined(summary, findings)

    def test_the_fixture_keeps_the_contracts_and_agrees_with_itself(self) -> None:
        summary, findings = texts()
        audit = joined(summary, findings)
        self.assertEqual(audit.summary, summary)
        self.assertEqual({f["on_run_date"] for f in findings}, set(health.TIMINGS))
        self.assertEqual({f["rests_on"] for f in findings}, set(statutes.RESTS_ON))
        self.assertEqual({f["state"] for f in findings}, {health.CANDIDATE})

    def test_the_fixture_s_release_is_recorded(self) -> None:
        record = (support.TOOLS / "fixtures" / "README.md").read_text(encoding="utf-8")
        self.assertIn(real().tag.name, record)

    def test_counts_that_are_not_the_findings_are_refused(self) -> None:
        self.refused("counts .* findings, and the file holds", lambda _, f: f.pop())
        self.refused("by state", lambda s, _: s["findings"]["by_state"].update(confirmed=1))
        check = "findings"
        self.refused("repealed are not", lambda s, _: s[check]["by_check"][0].update(confirmed=1))
        self.refused(
            "day of the run",
            lambda s, _: s[check]["by_check"][0]["on_run_date"].update(current=1),
        )
        self.refused("more laws read", lambda s, _: s["collection"].update(norms=1))

    def test_findings_of_a_check_that_is_held_back_are_refused(self) -> None:
        held = {"reason": "x", "candidate": 1, "confirmed": 0, "withdrawn": 0, "on_run_date": None}
        self.refused("held back", lambda s, _: s["findings"]["by_check"][0].update(held_back=held))

    def test_a_finding_that_breaks_a_rule_is_refused(self) -> None:
        self.refused("order of ids", lambda _, f: f.reverse())
        self.refused("order of ids", lambda _, f: f.insert(0, f[0]))
        self.refused("its texts do not give", lambda _, f: f[0]["texts"][0].update(norm="OTHER"))
        self.refused("breaks the contract finding", lambda _, f: f[0].update(state="confirmed"))
        self.refused("breaks the contract finding", lambda _, f: f[0]["texts"].reverse())
        url = {"official_url": "javascript:alert(1)"}
        self.refused("breaks the contract finding", lambda _, f: f[0]["texts"][0].update(url))
        self.refused("breaks the contract audit", lambda s, _: s.update(notice="All is well."))

    def test_a_release_of_another_place_or_day_is_refused(self) -> None:
        summary, findings = texts()
        for tag in ("PT-2026-12-24-9", "ES-2020-01-01-9"):
            with self.assertRaisesRegex(health.AuditError, "holds the audit of ES"):
                joined(summary, findings, tag)
        for tag in ("v1.0", "ES-2026-12-24", "../ES-2026-12-24-9"):
            with self.assertRaisesRegex(health.AuditError, "not the release of an audit"):
                joined(summary, findings, tag)

    def test_the_schemas_added_keywords_are_held(self) -> None:
        summary, _ = texts()
        self.assertEqual(contracts.errors(contracts.AUDIT_SUMMARY, summary), [])
        changes: tuple[Callable[[dict[str, Any]], object], ...] = (
            lambda s: s["findings"]["by_check"].reverse(),
            lambda s: s["findings"]["by_check"].append(s["findings"]["by_check"][0]),
            lambda s: s["run"]["texts"].update(commit="0" * 40),
        )
        for change in changes:
            wrong = copy.deepcopy(summary)
            change(wrong)
            self.assertNotEqual(contracts.errors(contracts.AUDIT_SUMMARY, wrong), [])
        _, (finding, *_) = texts()
        finding["texts"][0]["norm"] = "two words"
        self.assertNotEqual(contracts.errors(contracts.FINDING, finding), [])

    def test_a_folder_with_a_file_missing_or_two_audits_of_a_place_is_refused(self) -> None:
        folder = Path(tempfile.mkdtemp(dir=support.scratch()))
        shutil.copytree(audits.AUDITS / "ES", folder / "a")
        shutil.copytree(audits.AUDITS / "ES", folder / "b")
        with self.assertRaisesRegex(health.AuditError, "two audits"):
            health.load(folder)
        (folder / "a" / health.FINDINGS).unlink()
        with self.assertRaisesRegex(health.AuditError, "cannot be read"):
            health.load(folder)


class Tab(unittest.TestCase):
    page = property(lambda _self: support.page(support.real_site(), TAB))

    def test_every_number_shown_large_is_one_the_summary_gives(self) -> None:
        given: set[str] = set()

        def gather(value: object) -> None:
            if isinstance(value, dict):
                for item in value.values():
                    gather(item)
            elif isinstance(value, list):
                for item in value:
                    gather(item)
            elif isinstance(value, int):
                given.add(values.number(value))

        gather(real().summary)
        shown = re.findall(r'(?:-number">|</dt><dd>)([0-9,]+)</', self.page)
        self.assertGreater(len(shown), 9)
        self.assertLessEqual(set(shown), given)
        self.assertIn("A program read 12,507 of the 12,511 laws", self.page)

    def test_it_uses_the_release_s_notice_and_says_unchecked_of_what_is(self) -> None:
        self.assertIn(real().summary["notice"], self.page)
        self.assertEqual(self.page.count(">Not checked yet<"), statutes.SAMPLE)
        self.assertIn("No one has checked a finding yet.", self.page)

    def test_a_finding_shown_links_to_both_official_texts(self) -> None:
        for finding in statutes.sample(real()):
            self.assertEqual(finding["on_run_date"], "current")
            self.assertIn(finding["statement"], self.page)
            for text in finding["texts"]:
                self.assertIn(f'href="{text["official_url"]}"', self.page)

    def test_each_check_held_back_is_named_with_its_reason(self) -> None:
        for item in real().summary["findings"]["by_check"]:
            if item["held_back"] is not None:
                self.assertIn(statutes.CHECKS[item["check"]][0], self.page)
                self.assertIn(item["held_back"]["reason"].replace("'", "&#x27;"), self.page)

    def test_it_names_the_run_and_links_the_release_and_serves_no_findings(self) -> None:
        audit = real()
        self.assertIn(audit.summary["run"]["audit_commit"], self.page)
        for name in ("audit-summary.json", "faults.jsonl", "complexity.json"):
            self.assertIn(f'href="{audit.file(name)}"', self.page)
        self.assertIn("CC BY 4.0", self.page)
        self.assertEqual(list(support.real_site().rglob("faults.jsonl")), [])

    def test_only_a_place_with_an_audit_has_the_tabs(self) -> None:
        site = support.real_site()
        self.assertIn(
            'href="../../jurisdictions/ES/statute-health/"', support.page(site, "jurisdictions/ES")
        )
        for place in ("PT", "ZZ"):
            self.assertNotIn("tabs", support.page(site, f"jurisdictions/{place}"))
            self.assertFalse((site / "jurisdictions" / place / "statute-health").exists())
        self.assertNotIn("Statute health", support.page(support.demo_site(), "jurisdictions/ES"))

    def test_an_audit_of_an_invented_place_is_refused(self) -> None:
        export = support.site(made_up=False).export
        folder = Path(tempfile.mkdtemp(dir=support.scratch()))
        summary, findings = texts()
        for part in (summary, *findings):
            part["jurisdiction"] = "ZZ"
        for finding in findings:
            finding["id"] = health.finding_id(finding)
        findings.sort(key=lambda f: str(f["id"]))
        audits.write(folder, "owner/name", "ZZ-2026-12-24-9", summary, findings)
        with self.assertRaisesRegex(build.BuildError, "no page to show it on"):
            build.audits_for(export, folder)


class Checked(unittest.TestCase):
    def test_every_checked_finding_is_listed_with_who_read_it(self) -> None:
        folder = Path(tempfile.mkdtemp(dir=support.scratch()))
        audits.made_up(folder / "ES", checked=90)
        site = built(folder)
        self.assertEqual(checks.check(site), [])
        tab = support.page(site, TAB)
        self.assertEqual(tab.count('class="verdict"'), statutes.NEWEST)
        self.assertIn("Every checked finding", tab)
        first = support.page(site, f"{TAB}/checked")
        second = support.page(site, f"{TAB}/checked/2")
        listed = statutes.checked(health.read(folder / "ES"))
        self.assertEqual(len(listed), 90)
        for finding in listed:
            self.assertEqual((first + second).count(f">{finding['id']}<"), 1)
        self.assertIn("Checked by made-up-reader-", first)
        self.assertIn("without a model", first + second)
        self.assertIn(statutes.CONFIRMED_MEANS, first)

    def test_a_few_checked_findings_stay_on_the_tab(self) -> None:
        folder = Path(tempfile.mkdtemp(dir=support.scratch()))
        audits.made_up(folder / "ES", checked=3)
        site = support.site(made_up=True)
        audit = health.read(folder / "ES")
        self.assertEqual(list(statutes.checked_pages(site, audit)), [])
        self.assertNotIn("Every checked finding", statutes.readings(audit, "../"))

    def test_a_reader_s_note_is_shown_as_text(self) -> None:
        finding = audits.made_up_finding(1, health.CONFIRMED)
        finding["review"]["note"] = "<script>alert(1)</script>"
        self.assertNotIn("<script>", statutes.entry(finding))


class Field(unittest.TestCase):
    def test_a_dot_stands_for_as_few_findings_as_the_field_can_hold(self) -> None:
        for total, per in ((0, 1), (400, 1), (401, 10), (24657, 100), (40001, 1000)):
            self.assertEqual(statutes.scale(total), per, total)

    def test_the_first_finding_confirmed_lights_a_dot(self) -> None:
        drawn = statutes.field({"candidate": 24655, "confirmed": 1, "withdrawn": 1}, 24657)
        self.assertEqual(drawn.count("<i"), 247)
        self.assertEqual(drawn.count('class="on"'), 1)
        self.assertEqual(drawn.count('class="struck"'), 1)
        none = statutes.field({"candidate": 24657, "confirmed": 0, "withdrawn": 0}, 24657)
        self.assertNotIn('class="on"', none)


if __name__ == "__main__":
    unittest.main()
