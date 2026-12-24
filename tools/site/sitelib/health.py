"""Read the audits of whole law collections, and refuse one whose files disagree.

An audit is one release of lefttocodify/open-world-audits: a program read every
law of a country's collection and wrote down what it found. The site reads two
of its files, `audit-summary.json`, which counts, and `faults.jsonl`, which holds
one finding on each line. A folder of audits holds one folder for each audited
place, with those two files and `release.json`, which the fetch writes and which
names the release they are from.

Every number the pages show is one the summary gives. The findings are counted
here all the same, and only to hold the summary to them: a summary that counts
other findings than its file holds is refused, and no count made here is shown.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sitelib import contracts

SUMMARY, FINDINGS, RELEASE = "audit-summary.json", "faults.jsonl", "release.json"
CANDIDATE, CONFIRMED, WITHDRAWN = "candidate", "confirmed", "withdrawn"
STATES = (CANDIDATE, CONFIRMED, WITHDRAWN)
TIMINGS = ("current", "past", "future")
DATED = "reference-to-repealed"
"""The check whose findings say how they stand on the day of the run."""
INVENTED = "ZZ"
"""The code of the invented country. An audit of it is a worked example, and is not read."""
TAG = re.compile(
    r"(?P<place>[A-Z]{2}(?:-[A-Z0-9]{1,3})?(?:/[a-z0-9]+(?:-[a-z0-9]+)*)?|INT-[a-z0-9]+(?:-[a-z0-9]+)*)"
    r"-(?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2})-(?P<run>[1-9][0-9]*)"
)
"""A release's tag: the place, the day of the run and the number of the run that made it."""
REPO = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+")
KEY_FIELDS = ("role", "jurisdiction", "norm", "provision", "version", "language")
ID_DIGITS = 16
SHOWN = 3
"""How many of the lines that say how a file breaks its contract are shown."""

Json = dict[str, Any]


class AuditError(Exception):
    """An audit's files break a contract, or disagree with each other."""


@dataclass(frozen=True)
class Tag:
    """A release's tag, read into its three parts."""

    name: str
    place: str
    date: str
    run: int


@dataclass(frozen=True)
class Audit:
    """One audit, as its release gives it."""

    repo: str
    tag: Tag
    summary: Json
    findings: tuple[Json, ...]

    @property
    def release(self) -> str:
        """Return the address of the release's page."""
        return f"https://github.com/{self.repo}/releases/tag/{self.tag.name}"

    def file(self, name: str) -> str:
        """Return the address a file of the release is downloaded from."""
        return f"https://github.com/{self.repo}/releases/download/{self.tag.name}/{name}"


def read_tag(name: str) -> Tag | None:
    """Return a tag's parts, or None where it is not the tag of an audit."""
    match = TAG.fullmatch(name)
    if match is None:
        return None
    return Tag(name, match["place"], match["date"], int(match["run"]))


def finding_id(finding: Json) -> str:
    """Return the id a finding must carry, from its check and its texts, as contract 4 forms it."""
    lines = sorted("\t".join(text[f] or "" for f in KEY_FIELDS) for text in finding["texts"])
    key = "\n".join([str(finding["check"]), *lines])
    digits = hashlib.sha256(key.encode("utf-8")).hexdigest()[:ID_DIGITS]
    return f"{finding['jurisdiction']}:{finding['check']}:{digits}"


def parsed(where: str, text: str) -> Json:
    """Return the JSON object a text holds.

    Raises:
        AuditError: it is not one JSON object.
    """
    try:
        data = json.loads(text)
    except ValueError as error:
        raise AuditError(f"{where} cannot be read as JSON: {error}") from error
    if not isinstance(data, dict):
        raise AuditError(f"{where} does not hold one JSON object")
    return data


def hold(where: str, kind: str, data: Json) -> Json:
    """Return a value once it keeps its contract.

    Raises:
        AuditError: it breaks the contract.
    """
    found = contracts.errors(kind, data)
    if found:
        more = f", and {len(found) - SHOWN} more" if len(found) > SHOWN else ""
        raise AuditError(
            f"{where} breaks the contract {kind}: {'; '.join(found[:SHOWN])}{more}. "
            "If the contract has changed, copy the new schemas into tools/site/schemas/"
        )
    return data


def read_findings(where: str, text: str) -> Iterator[Json]:
    """Yield each finding of the file, held to its contract and to its own id.

    Raises:
        AuditError: a line is no finding, or the lines are not in the order of their ids.
    """
    before = ""
    for number, line in enumerate(text.removesuffix("\n").split("\n") if text else (), 1):
        place = f"{where}, line {number},"
        finding = hold(place, contracts.FINDING, parsed(place, line))
        if finding["id"] != finding_id(finding):
            raise AuditError(f"{place} has the id {finding['id']}, which its texts do not give")
        if finding["id"] <= before:
            raise AuditError(f"{place} is out of the order of ids, or is there twice")
        before = finding["id"]
        yield finding


def disagreements(tag: Tag, summary: Json, findings: Sequence[Json]) -> Iterator[str]:
    """Yield each way in which an audit's tag, its summary and its findings disagree."""
    place, day = summary["jurisdiction"], summary["run"]["date"]
    if (place, day) != (tag.place, tag.date):
        yield f"the release {tag.name} holds the audit of {place} on {day}"
    others = {finding["jurisdiction"] for finding in findings} - {place}
    if others:
        yield f"the findings are of {', '.join(sorted(others))} too"
    counted = summary["findings"]
    if counted["total"] != len(findings):
        yield f"the summary counts {counted['total']} findings, and the file holds {len(findings)}"
    states = Counter(finding["state"] for finding in findings)
    if counted["by_state"] != {state: states[state] for state in STATES}:
        yield "the summary's counts by state are not those of the findings"
    for item in counted["by_check"]:
        check = item["check"]
        mine = [finding for finding in findings if finding["check"] == check]
        states = Counter(finding["state"] for finding in mine)
        if any(item[state] != states[state] for state in STATES):
            yield f"the summary's counts of {check} are not those of the findings"
        timings = Counter(finding["on_run_date"] for finding in mine)
        if check == DATED and item["on_run_date"] != {name: timings[name] for name in TIMINGS}:
            yield f"the summary's counts of {check} by the day of the run are not the findings'"
        if item["held_back"] is not None and mine:
            yield f"the check {check} is held back, and the file holds findings of it"
    collection = summary["collection"]
    if collection["norms_parsed"] > collection["norms"]:
        yield "the summary counts more laws read than the collection holds"


def assembled(repo: str, name: str, summary: str, findings: str) -> Audit:
    """Return the audit that a release's two files make, once they keep every rule.

    Raises:
        AuditError: the repository or the tag has another form, a file breaks its
            contract, or the files disagree.
    """
    tag = read_tag(name)
    if tag is None or not REPO.fullmatch(repo):
        raise AuditError(f"{name!r} of {repo!r} is not the release of an audit")
    where = f"{SUMMARY} of {name}"
    counts = hold(where, contracts.AUDIT_SUMMARY, parsed(where, summary))
    found = tuple(read_findings(f"{FINDINGS} of {name}", findings))
    for problem in disagreements(tag, counts, found):
        raise AuditError(f"the files of {name} disagree: {problem}")
    return Audit(repo, tag, counts, found)


def read(folder: Path) -> Audit:
    """Read one audit from its folder.

    Raises:
        AuditError: a file is missing, breaks its contract, or disagrees with another.
    """
    try:
        texts = [(folder / n).read_text(encoding="utf-8") for n in (RELEASE, SUMMARY, FINDINGS)]
    except (OSError, UnicodeDecodeError) as error:
        raise AuditError(f"the audit in {folder} cannot be read: {error}") from error
    release = parsed(str(folder / RELEASE), texts[0])
    return assembled(str(release.get("repo")), str(release.get("tag")), texts[1], texts[2])


def load(folder: Path) -> dict[str, Audit]:
    """Read every audit in a folder, by the id of its place.

    Raises:
        AuditError: an audit cannot be used, or two are of one place.
    """
    if not folder.is_dir():
        raise AuditError(f"{folder} is not a folder")
    audits: dict[str, Audit] = {}
    for path in sorted(folder.rglob(RELEASE)):
        audit = read(path.parent)
        if audit.tag.place in audits:
            raise AuditError(f"{folder} holds two audits of {audit.tag.place}")
        audits[audit.tag.place] = audit
    return audits


def tags(audits: Mapping[str, Audit]) -> dict[str, str]:
    """Return the tag of each place's audit, which `built.json` names."""
    return {place: audit.tag.name for place, audit in sorted(audits.items())}
