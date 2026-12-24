"""Cut a small audit from a real one, or write one of made-up findings that were checked.

    python3 tools/site/fixtures/audit.py cut --audit AUDIT --out OUT
    python3 tools/site/fixtures/audit.py made-up --out OUT [--checked COUNT]

`cut` reads one audit, such as the folder `ES` that `fetch_audits.py` writes, and
keeps the first few findings of each kind: by what a finding rests on, and by how
it stands on the day of the run. The findings are the real ones, unchanged. The
summary is the real one with its counts of findings changed to those kept.

`made-up` writes an audit of Spain whose laws, findings, readers and notes are all
invented, so that the pages can be judged and tested with checked findings in
them: no real law stands under an invented reading.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sitelib import health
from sitelib.health import Json

AUDITS = Path(__file__).resolve().parent / "audits"
"""The cut that the tests and the checks of a pull request build from."""
OF_EACH = 8
UNREAD = 30
MISREAD_EVERY = 4
MADE_UP_TAG = "ES-2031-01-02-1"
MADE_UP_REPO = "made-up/audits"


def counted(findings: Iterable[Json]) -> Json:
    """Return the counts a summary gives of the findings of one check."""
    listed = list(findings)
    states = Counter(finding["state"] for finding in listed)
    return {state: states[state] for state in health.STATES}


def recounted(summary: Json, findings: Sequence[Json]) -> Json:
    """Return a summary with its counts changed to those of these findings."""
    new = copy.deepcopy(summary)
    new["findings"].update(total=len(findings), by_state=counted(findings))
    for item in new["findings"]["by_check"]:
        mine = [finding for finding in findings if finding["check"] == item["check"]]
        item.update(counted(mine))
        if item["check"] == health.DATED:
            timings = Counter(finding["on_run_date"] for finding in mine)
            item["on_run_date"] = {name: timings[name] for name in health.TIMINGS}
    return new


def write(out: Path, repo: str, tag: str, summary: Json, findings: Sequence[Json]) -> None:
    """Write one audit's folder, as the fetch writes it."""
    out.mkdir(parents=True, exist_ok=True)
    release = {"repo": repo, "tag": tag}
    for name, data in ((health.RELEASE, release), (health.SUMMARY, summary)):
        text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        (out / name).write_text(text, encoding="utf-8")
    lines = "".join(json.dumps(finding, ensure_ascii=False) + "\n" for finding in findings)
    (out / health.FINDINGS).write_text(lines, encoding="utf-8")
    health.read(out)


def cut(audit: health.Audit, of_each: int = OF_EACH) -> list[Json]:
    """Return the first findings of each kind, in the order of the file."""
    taken: Counter[tuple[str, str, str]] = Counter()
    kept = []
    for finding in audit.findings:
        kind = (finding["check"], finding["rests_on"], str(finding["on_run_date"]))
        taken[kind] += 1
        if taken[kind] <= of_each:
            kept.append(finding)
    return kept


def made_up_finding(number: int, state: str) -> Json:
    """Return a finding between two invented laws, with an invented reading unless unchecked."""
    norms = (f"MADE-UP-{number}", f"MADE-UP-{number + 1000}")
    texts = [
        {
            "role": role,
            "jurisdiction": "ES",
            "norm": norm,
            "provision": f"{norm.lower()}/article-{number % 9 + 1}",
            "version": day,
            "language": "en",
            "raw_sha256": f"{number:064x}",
            "official_url": f"https://laws.example/{norm.lower()}",
            "authentic": False,
        }
        for role, norm, day in (
            ("citing", norms[0], "2030-01-01"),
            ("cited", norms[1], "2030-06-01"),
        )
    ]
    read = {
        "account": f"made-up-reader-{number % 5}",
        "model": f"example-model-{number % 2}" if number % 3 else None,
        "at": f"2031-01-{number % 27 + 1:02d}T10:00:00Z",
        "note": "Made up: article 4 is of the law named just before it.",
    }
    finding: Json = {
        "id": "",
        "jurisdiction": "ES",
        "check": health.DATED,
        "rests_on": "parsed-text",
        "on_run_date": "current",
        "texts": texts,
        "statement": f"Made up: a provision of {norms[0]} cites one of {norms[1]}, which is "
        "recorded as repealed.",
        "theorem": f"Countries.ES.Findings.made_up_{number}",
        "state": state,
        "review": None if state == health.CANDIDATE else read,
    }
    finding["id"] = health.finding_id(finding)
    return finding


def made_up(out: Path, checked: int, unread: int = UNREAD) -> None:
    """Write an audit of invented laws, `checked` of whose findings have an invented reading."""
    findings = [
        made_up_finding(
            number,
            health.CANDIDATE
            if number >= checked
            else health.WITHDRAWN
            if number % MISREAD_EVERY == 1
            else health.CONFIRMED,
        )
        for number in range(checked + unread)
    ]
    findings.sort(key=lambda finding: str(finding["id"]))
    summary = copy.deepcopy(health.read(AUDITS / "ES").summary)
    summary["run"]["date"] = "2031-01-02"
    summary["collection"]["description"] = "Made up: laws that were invented for design work."
    write(out, MADE_UP_REPO, MADE_UP_TAG, recounted(summary, findings), findings)


def main(argv: Sequence[str] | None = None) -> int:
    """Write the audit that was asked for."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    cutting = commands.add_parser("cut", help="keep a few findings of a real audit")
    cutting.add_argument("--audit", type=Path, required=True, help="the folder of one audit")
    cutting.add_argument("--out", type=Path, default=AUDITS / "ES", help="the folder to write")
    making = commands.add_parser("made-up", help="write an audit of invented laws")
    making.add_argument("--out", type=Path, required=True, help="the folder to write")
    making.add_argument("--checked", type=int, default=90, help="how many are checked")
    arguments = parser.parse_args(argv)
    if arguments.command == "cut":
        audit = health.read(arguments.audit)
        kept = cut(audit)
        summary = recounted(audit.summary, kept)
        write(arguments.out, audit.repo, audit.tag.name, summary, kept)
        print(f"{len(kept)} findings of {audit.tag.name} written to {arguments.out}")
    else:
        made_up(arguments.out / "ES", arguments.checked)
        print(f"a made-up audit written to {arguments.out / 'ES'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
