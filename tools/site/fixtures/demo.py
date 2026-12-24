"""Write a made-up export folder, so that the pages can be judged with data in them.

    python3 tools/site/fixtures/demo.py --base EXPORT --out OUT [--places N]

EXPORT is a real export folder: `board.json`, `cells/` and `matrix/`. OUT is the
folder to write, absent or empty. What is written is for design work only, and no
job publishes it. Every file says so in its field `fixture`, which the contracts
keep for made-up files and which puts a banner on every page built from it.

What is made up: the levels, the flags, the claims, the accounts, the reviews, the
dates and every count. The account that asked the text mirror for a source's text
is made up as well, for two sources of each three, and the others name none.
So is what a level rests on: of the cells at L2, some rest on a cross-read, some
on a dual-model reading that raises them, and some have both. A cell at L1 with
the mark `dual-model` has a reading that does not raise it.
A cell outside Zedland is Zedland's invented cell of the same topic,
copied under another place's name with the numbers and choices in its answer
changed, so its rule, its cases and its quotes are still Zedland's invented law.
A cell of a real place that EXPORT holds is left out, so that no real law stands
under a made-up level or a made-up account. The same seed gives the same files.
"""

from __future__ import annotations

import argparse
import copy
import datetime
import hashlib
import json
import random
import statistics
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sitelib import export

Json = dict[str, Any]

FIXTURE = (
    "Made up for design work by tools/site/fixtures/demo.py. Every level, flag, claim, "
    "account, review, date and count is invented. Every cell outside Zedland is Zedland's invented "
    "cell copied under another place's name, with the numbers and choices in its answer "
    "changed. No law says what this file says."
)
SEED = 20261211
PLACES = 64
TEMPLATE = "ZZ"
"""The invented jurisdiction whose cells are copied."""

# How many of each 16 chosen places get every topic, many, some and few.
COMPLETE, DEEP, MEDIUM = 1, 4, 5
BLOCKED_PLACES = 5
CLAIMS = 37
WINDOW = 75
"""How many days before the export's date the made-up work is spread over."""

LEVELS = ("L1", "L2", "L3")
MERGED = ("merged", *LEVELS)
LEVEL_WEIGHTS = (30, 52, 18)
ACCOUNTS = ("ada", "bao", "chidi", "dana", "emre", "farah", "goran", "hina", "ines", "jomo")
MODELS = ("example-model-a", "example-model-b")
BLOCKED_PLACE = "Made up: no official source can be imported for this place yet."
BLOCKED_CELL = "Made up: the text this topic needs is not in the mirror yet."
SEARCHED = ("Made-up search: every act in force, for the words this topic names",)
STANDARD = "Made-up standard: what is reasonable in the circumstances"
GAP = "Made up: an act that may matter is not in the mirror"
NOT_APPLICABLE = "Made up: the text says the institution does not exist here"
NOT_DONE_FLAGS = frozenset({"partial", "disputed", "under-re-review"})
REVIEW_NUMBERS = (2, 400)
"""The least and the most a made-up review's number can be."""
SECOND_READINGS = ("cross-read", "dual-model", "both")
"""What stands behind a made-up cell at L2: one kind of second reading, or the two."""
UNREQUESTED = 3
"""Of each this many made-up sources, one names no account that asked for its text."""

HOURS_IN_MONTH = 170
PERCENT = 100
OUTCOME_ODDS = (
    ("determined", 80),
    ("undetermined", 7),
    ("no-rule", 5),
    ("delegated", 4),
    ("not-applicable", 4),
)


class DemoError(Exception):
    """The base export does not hold what the made-up data is copied from."""


def account(name: str) -> Json:
    """Return a made-up account, whose login says that it is made up."""
    return {"account_id": 900000 + ACCOUNTS.index(name), "login": f"made-up-{name}"}


def split_points(paid: int, pending: int, index: int) -> list[Json]:
    """Return an account's made-up points by rule: for cells, and for some findings checked."""
    batches, misread = (index + 4, 3) if paid and index % 3 != 1 else (0, 0)
    rules = [
        ("cell", paid - batches - misread, pending),
        ("finding_check", batches, 0),
        ("misreading", misread, 0),
    ]
    return [
        {"rule": rule, "paid": points, "pending": waiting}
        for rule, points, waiting in rules
        if points or waiting
    ]


def commit_of(text: str) -> str:
    """Return 40 hexadecimal characters that stand for a commit and name none."""
    return hashlib.sha256(f"made up: {text}".encode()).hexdigest()[:40]


def rounded(number: float) -> int:
    """Round a positive number to two significant digits, as laws tend to write amounts."""
    whole = max(1, round(number))
    scale = int(10 ** max(0, len(str(whole)) - 2))
    return max(scale, round(whole / scale) * scale)


def vary(shape: Json, value: Any, rng: random.Random) -> Any:  # noqa: ANN401, PLR0911, PLR0912  (one branch for each shape)
    """Return a value of the same shape with its numbers and choices changed."""
    kind = shape["type"]
    if value is None:
        return None
    if kind == "structure":
        return {
            **value,
            **{f["key"]: vary(f["shape"], value[f["key"]], rng) for f in shape["fields"]},
        }
    if kind == "outcome":
        if value.get("case") != "determined":
            return value
        return {**value, "value": vary(shape["item"], value["value"], rng)}
    if kind == "list":
        return [vary(shape["item"], item, rng) for item in value]
    if kind == "option":
        return vary(shape["item"], value, rng)
    if kind == "variant":
        for case in shape["cases"]:
            if case["case"] == value.get("case"):
                changed = {f["key"]: vary(f["shape"], value[f["key"]], rng) for f in case["fields"]}
                return {**value, **changed}
        return value
    if kind == "integer":
        if value == 0:
            return 0
        return max(1, value + rng.choice((-2, -1, -1, 0, 0, 0, 1, 1, 2, 3)) * max(1, value // 12))
    if kind == "money":
        return {**value, "minor": rounded(value["minor"] * rng.uniform(0.45, 1.9))}
    if kind == "rate":
        amount = vary({"type": "money"}, value["amount"], rng)
        if value["per"] == {"case": "hour"} and rng.random() < 1 / 3:
            monthly = {**amount, "minor": rounded(amount["minor"] * HOURS_IN_MONTH)}
            return {"amount": monthly, "per": {"case": "month"}}
        return {**value, "amount": amount}
    if kind == "ratio":
        if value["den"] != PERCENT:
            return value
        return {**value, "num": min(PERCENT, max(0, value["num"] + rng.randint(-9, 9)))}
    if kind == "duration":
        return {**value, "count": max(1, round(value["count"] * rng.uniform(0.6, 1.5)))}
    if kind == "enumeration":
        if rng.random() < 1 / 2:
            return value
        return rng.choice([entry["value"] for entry in shape["values"]])
    if kind == "boolean":
        return value if rng.random() < 2 / 3 else not value
    return value


def outcome_for(template: Json, answer_type: Json, rng: random.Random) -> Json:
    """Return a made-up outcome for a copied cell, from the outcome of Zedland's."""
    case = rng.choices([c for c, _ in OUTCOME_ODDS], [w for _, w in OUTCOME_ODDS])[0]
    basis = template.get("basis") or template.get("evidence") or []
    if template["case"] != "determined" or not basis or case == "determined":
        if template["case"] == "determined" and answer_type["type"] != "narrowed":
            return {**template, "value": vary(answer_type, template["value"], rng)}
        return copy.deepcopy(template)
    if case == "undetermined":
        blocker = rng.choice(
            (
                {"case": "human", "cite": basis[0], "standard": STANDARD, "note": ""},
                {"case": "gap", "what": GAP},
                {"case": "outside", "kind": "case-law", "what": "Made up: the courts decide"},
            )
        )
        return {"case": "undetermined", "blockers": [blocker]}
    if case == "no-rule":
        return {"case": "no-rule", "searched": list(SEARCHED), "evidence": []}
    if case == "delegated":
        return {"case": "delegated", "to": {"case": "below"}, "basis": basis[:1]}
    return {"case": "not-applicable", "why": NOT_APPLICABLE, "basis": basis[:1]}


def trust_for(
    level: str, marks: Sequence[str], settles: bool, when: datetime.date, rng: random.Random
) -> Json:
    """Return a made-up trust record for a cell at a level, before what the level rests on."""
    flags = []
    if rng.random() < 1 / 14:
        flags.append(rng.choice(("stale", "partial", "disputed", "checklist-behind")))
    extra = ["dual-model"] if level == "L1" and rng.random() < 1 / 6 else []
    return {
        "level": level,
        "done": level != "L1" and not NOT_DONE_FLAGS.intersection(flags),
        "flags": flags,
        "marks": sorted({*marks, *extra}),
        "placeholder": False,
        "settles": settles,
        "revision": 1,
        "texts_commit": commit_of("texts"),
        "last_checked": f"{when.isoformat()}T09:00:00Z",
        "review_due": (when + datetime.timedelta(days=365)).isoformat(),
        "source_tier": "official",
    }


def resting(trust: Json, second: str | None) -> Json:
    """Return a made-up trust record that says what its level rests on.

    `second` is what stands behind a cell at L2, one of `SECOND_READINGS`, and
    None at any other level. A cell read by a second model carries the mark
    `dual-model`, and its level rests on that reading where no cross-read stands.
    """
    rests_on = {
        "L1": None,
        "L2": "dual-model" if second == "dual-model" else "cross-read",
        "L3": "expert",
    }
    read = ["dual-model"] if second in ("dual-model", "both") else []
    return {
        **trust,
        "rests_on": rests_on[trust["level"]],
        "marks": sorted({*trust["marks"], *read}),
    }


def people(trust: Json, commit: str, when: datetime.date, rng: random.Random) -> list[Json]:
    """Return the made-up ledger entries behind a cell with a trust record.

    A cell with the mark `dual-model` has a second model's entry, from its
    author's account. At L2 the second model is another than the author's and
    the reading raises the revision. At L1 it is the author's own model, so the
    reading raises nothing. A level that rests on a dual-model reading has no
    cross-read, so no reviewer.
    """
    level = trust["level"]
    names = rng.sample(ACCOUNTS, 3)
    roles = ["author", "reviewer", "expert"][: LEVELS.index(level) + 1]
    entries: list[Json] = [
        {
            "role": role,
            "account": account(name),
            "revision": 1,
            "commit": commit,
            "agent": None if role == "expert" else "example-agent",
            "model": None if role == "expert" else rng.choice(MODELS),
            "date": when.isoformat(),
            "withdrawn": None,
        }
        for role, name in zip(roles, names, strict=False)
    ]
    if trust["rests_on"] == "dual-model":
        entries = [entry for entry in entries if entry["role"] != "reviewer"]
    if "dual-model" in trust["marks"]:
        author = entries[0]
        raises = level != "L1"
        other = next(model for model in MODELS if model != author["model"])
        entries.insert(
            1,
            {
                **author,
                "role": "second-model",
                "model": other if raises else author["model"],
                "raises": raises,
            },
        )
    return entries


def reviews_for(cell: Json, rng: random.Random, later: random.Random) -> list[Json]:
    """Return the reviews of a cell with a trust record: its own, and those its record needs.

    The cell's own reviews stay, since its cases name their folders. A cell with
    the mark `dual-model` gets a dual-model reading where it has none, and a cell
    whose level rests on a cross-read or on an expert's review gets a cross-read.

    `later` is a second run of made-up numbers. The reading that stands beside a
    cross-read takes its number from there: it is a number the made-up data did
    not hold before, and so every other made-up value stays what it was.
    """
    reviews: list[Json] = copy.deepcopy(cell["reviews"])
    kinds = {review["kind"] for review in reviews}
    rests_on = cell["trust"]["rests_on"]
    wanted: list[tuple[str, random.Random]] = []
    if "dual-model" in cell["trust"]["marks"]:
        wanted.append(("dual-model", later if rests_on == "cross-read" else rng))
    if rests_on in ("cross-read", "expert"):
        wanted.append(("cross-read", rng))
    taken = {review["number"] for review in reviews}
    for kind, numbers in wanted:
        if kind in kinds:
            continue
        number = numbers.randint(*REVIEW_NUMBERS)
        while number in taken:
            number += 1
        taken.add(number)
        reviews.append({"number": number, "kind": kind})
    return sorted(reviews, key=lambda review: review["number"])


def requester(source: Json) -> Json | None:
    """Return the made-up account that asked the text mirror for a source's text, or None.

    It follows from the snapshot alone, so every cell that cites a snapshot names
    the same account, and no draw of the seed is spent on it. None stands for a
    snapshot that records no such account, as the project's own imports do.
    """
    snapshot = "/".join(
        str(source[key]) for key in ("jurisdiction", "provision", "version", "language")
    )
    pick = int(commit_of(f"requester of {snapshot}"), 16)
    if pick % UNREQUESTED == 0:
        return None
    return account(ACCOUNTS[pick // UNREQUESTED % len(ACCOUNTS)])


def cited(source: Json) -> Json:
    """Return a cell's source as a revision of the ledger records a snapshot it cites."""
    return {
        "jurisdiction": source["jurisdiction"],
        "provision": source["provision"],
        "version": source["version"],
        "language": source["language"],
        "publisher": source["publisher"],
        "tier": source["tier"],
        "fetched_at": None,
        "requested_by": source.get("requested_by"),
    }


class Demo:
    """One made-up export, grown from a real one."""

    def __init__(self, base: export.Export, places: int, seed: int) -> None:
        """Copy the base export and make up work on some of its places."""
        self.rng = random.Random(seed)  # noqa: S311  (made-up data, nothing secret)
        # A second run of made-up choices, so that the first makes the ones it always made.
        self.later = random.Random(f"{seed}: what a level rests on")  # noqa: S311
        self.board: Json = copy.deepcopy(base.board)
        self.cells: dict[str, Json] = copy.deepcopy(base.cells)
        self.matrices = copy.deepcopy(base.matrices)
        self.today = datetime.date.fromisoformat(self.board["totals"]["today"]["date"])
        self.templates = {
            cell["topic"]: cell for cell in base.cells.values() if cell["jurisdiction"] == TEMPLATE
        }
        if not self.templates:
            raise DemoError(f"the base export holds no cell of {TEMPLATE} to copy")
        self.board["built_from"]["ledger_commit"] = commit_of("ledger")
        self._know_the_key()
        self._leave_out_the_real()
        self._level_the_invented()
        self._make_up(places)
        self._count()
        self._pay()

    def _when(self) -> datetime.date:
        """Return a made-up day, more likely a recent one."""
        back = int(WINDOW * self.rng.random() ** 2)
        return self.today - datetime.timedelta(days=back)

    def _entry(self, jurisdiction: str, topic: str) -> Json:
        """Return the board's own entry for one cell, to change in place."""
        for place in self.board["jurisdictions"]:
            if place["jurisdiction"] == jurisdiction:
                for cell in place["cells"]:
                    if cell["topic"] == topic:
                        found: Json = cell
                        return found
        raise DemoError(f"the board has no cell of {topic} in {jurisdiction}")

    def _second(self, cell: Json, level: str) -> str | None:
        """Choose what stands behind a cell at L2, and nothing for a cell at another level.

        A cell that lists a cross-read of its own does not rest on a dual-model
        reading alone: it has both.
        """
        if level != "L2":
            return None
        second = self.later.choice(SECOND_READINGS)
        cross_read = any(review["kind"] == "cross-read" for review in cell["reviews"])
        return "both" if second == "dual-model" and cross_read else second

    def _record(self, cell: Json, level: str) -> None:
        """Give a cell file a level, and write the same on the board and in the matrix."""
        when = self._when()
        commit = commit_of(cell["cell"])
        settles = bool(cell["trust"].get("settles", True))
        trust = trust_for(level, cell["trust"]["marks"], settles, when, self.rng)
        cell["trust"] = resting(trust, self._second(cell, level))
        cell["contributors"] = people(cell["trust"], commit, when, self.rng)
        cell["reviews"] = reviews_for(cell, self.rng, self.later)
        for source in cell["sources"]:
            source.pop("requested_by", None)
            asked = requester(source)
            if asked is not None:
                source["requested_by"] = asked
        cell["revisions"] = [
            {
                "revision": 1,
                "commit": commit,
                "merged_at": f"{when.isoformat()}T08:00:00Z",
                "change": "new",
                "level": level,
                "correction": None,
                "sources": sorted(
                    (cited(source) for source in cell["sources"]),
                    key=lambda c: (c["jurisdiction"], c["provision"], c["version"], c["language"]),
                ),
                "settles": settles,
                "withdrawn": None,
            }
        ]
        entry = self._entry(cell["jurisdiction"], cell["topic"])
        entry.update(
            state=level,
            rests_on=cell["trust"]["rests_on"],
            done=cell["trust"]["done"],
            since=when.isoformat(),
            flags=cell["trust"]["flags"],
            marks=cell["trust"]["marks"],
            human_points=len(cell["human_points"]),
            claim=None,
            blocked_reason=None,
        )
        matrix = self.matrices[cell["topic"], cell["topic_version"]]
        row = {
            "cell": cell["cell"],
            "jurisdiction": cell["jurisdiction"],
            "invented": cell["invented"],
            "scope_known": cell["scope_known"],
            "in_total": cell["in_total"],
            "trust": cell["trust"],
            "branch": cell["answer"]["branch"],
            "outcome": cell["answer"]["outcome"],
        }
        matrix["rows"] = sorted(
            [*(r for r in matrix["rows"] if r["cell"] != cell["cell"]), row],
            key=lambda r: r["cell"],
        )

    def _know_the_key(self) -> None:
        """Say on every cell of the board what its level rests on: nothing, until it has a level.

        An export that knows the key `rests_on` always writes it, on an open cell too.
        """
        for place in self.board["jurisdictions"]:
            for entry in place["cells"]:
                entry["rests_on"] = None

    def _leave_out_the_real(self) -> None:
        """Take out the base's cells of real places, so that no made-up file holds real law.

        Their places are left as the board shows a place with no cell: each such cell
        is open, and its row is out of its topic's matrix.
        """
        for cell_id in [key for key, cell in self.cells.items() if not cell["invented"]]:
            cell = self.cells.pop(cell_id)
            self._entry(cell["jurisdiction"], cell["topic"]).update(
                state="open",
                done=False,
                since=None,
                flags=[],
                marks=[],
                human_points=0,
                claim=None,
                blocked_reason=None,
            )
            matrix = self.matrices[cell["topic"], cell["topic_version"]]
            matrix["rows"] = [row for row in matrix["rows"] if row["cell"] != cell_id]

    def _level_the_invented(self) -> None:
        """Give the invented cells levels, as a ledger would."""
        for cell in self.cells.values():
            self._record(cell, self.rng.choices(LEVELS, LEVEL_WEIGHTS)[0])

    def _copy(self, place: Json, topic: str, level: str) -> None:
        """Copy Zedland's cell of a topic under another place's name."""
        template = self.templates[topic]
        cell = copy.deepcopy(template)
        cell["cell"] = f"{place['jurisdiction']}:{topic}"
        cell["jurisdiction"] = place["jurisdiction"]
        cell["invented"] = False
        cell["in_total"] = True
        cell["folder"] = place["folder"] + template["folder"].removeprefix("OWL/World/" + TEMPLATE)
        cell["answer"]["outcome"] = outcome_for(
            template["answer"]["outcome"], template["answer_type"], self.rng
        )
        self.cells[cell["cell"]] = cell
        self._record(cell, level)

    def _make_up(self, places: int) -> None:
        """Choose the places and make up their cells, their blocks and their claims."""
        rng = self.rng
        real = [p for p in self.board["jurisdictions"] if p["cells"] and not p["invented"]]
        chosen = rng.sample(real, min(places, len(real) - BLOCKED_PLACES))
        topics = sorted(self.templates)
        for index, place in enumerate(chosen):
            turn = index % 16
            levels: tuple[str, ...] = LEVELS
            weights: tuple[int, ...] = LEVEL_WEIGHTS
            if turn < COMPLETE:
                count, levels, weights = len(topics), LEVELS[1:], LEVEL_WEIGHTS[1:]
            elif turn < COMPLETE + DEEP:
                count = rng.randint(18, 38)
            elif turn < COMPLETE + DEEP + MEDIUM:
                count = rng.randint(6, 17)
            else:
                count = rng.randint(1, 5)
            place["source_guide"] = True
            for topic in rng.sample(topics, count):
                self._copy(place, topic, rng.choices(levels, weights)[0])
            if turn >= COMPLETE:
                for cell in place["cells"]:
                    if cell["state"] == "open" and rng.random() < 1 / 40:
                        cell.update(state="blocked", blocked_reason=BLOCKED_CELL)
        untouched = [p for p in real if all(c["state"] == "open" for c in p["cells"])]
        for place in rng.sample(untouched, min(BLOCKED_PLACES, len(untouched))):
            place["blocked_reason"] = BLOCKED_PLACE
            for cell in place["cells"]:
                cell.update(state="blocked", blocked_reason=BLOCKED_PLACE)
        open_cells = [c for p in real for c in p["cells"] if c["state"] == "open"]
        for cell in rng.sample(open_cells, min(CLAIMS, len(open_cells))):
            name = rng.choice(ACCOUNTS)
            cell["claim"] = {"account": account(name), "since": self._when().isoformat()}

    def _count(self) -> None:
        """Count the made-up work again, so that every count agrees with the cells."""
        board = self.board
        counted = [c for p in board["jurisdictions"] for c in p["cells"] if c["in_total"]]
        merged = [c for c in counted if c["state"] in LEVELS]
        totals = board["totals"]
        done = sum(c["done"] for c in counted)
        waits = [
            (self.today - datetime.date.fromisoformat(c["since"])).days
            for c in merged
            if c["state"] == "L1"
        ]
        totals.update(
            done=done,
            left=totals["cells"] - done,
            open=sum(c["state"] == "open" for c in counted),
            blocked=sum(c["state"] == "blocked" for c in counted),
            claimed=sum(c["claim"] is not None for c in counted),
            partial=sum("partial" in c["flags"] for c in merged),
            human_points=sum(c["human_points"] for c in merged),
            levels={
                "l1": sum(c["state"] == "L1" for c in merged),
                "l2": sum(c["state"] == "L2" for c in merged),
                "l3": sum(c["state"] == "L3" for c in merged),
                "unrecorded": 0,
            },
            freshness={
                "count": sum("stale" not in c["flags"] for c in merged),
                "of": len(merged),
            },
            review_backlog={
                "waiting": len(waits),
                "median_wait_days": round(statistics.median(waits)) if waits else None,
            },
        )
        totals["merged_cells"] = len(merged)
        totals["country_tier"]["done"] = done
        totals["source_tiers"]["official"] = len(merged)
        totals["today"]["landed"] = sum(c["since"] == self.today.isoformat() for c in merged)
        started = completed = with_merged = 0
        for place in board["jurisdictions"]:
            cells = place["cells"]
            known = [c for c in cells if c["scope_known"]]
            place["human_points"] = sum(c["human_points"] for c in cells)
            place["progress"]["count"] = sum(c["done"] for c in known)
            place["merged_cells"] = sum(c["state"] in MERGED for c in known)
            if place["invented"] or not cells:
                continue
            started += any(c["done"] for c in cells)
            completed += all(c["done"] for c in cells)
            with_merged += place["merged_cells"] > 0
        totals["jurisdictions"].update(
            started=started, completed=completed, with_merged_cells=with_merged
        )
        for topic in board["topics"]:
            mine = [c for c in merged if c["topic"] == topic["topic"]]
            topic.update(
                merged=len(mine),
                done=sum(c["done"] for c in mine),
                partial=sum("partial" in c["flags"] for c in mine),
                human_points=sum(c["human_points"] for c in mine),
                levels={
                    "l1": sum(c["state"] == "L1" for c in mine),
                    "l2": sum(c["state"] == "L2" for c in mine),
                    "l3": sum(c["state"] == "L3" for c in mine),
                    "unrecorded": 0,
                },
            )
            of_topic = [c for c in counted if c["topic"] == topic["topic"]]
            matrix = self.matrices.get((topic["topic"], topic["topic_version"]))
            if matrix is not None:
                matrix["coverage"].update(
                    covered=sum(row["in_total"] for row in matrix["rows"]),
                    done=sum(row["in_total"] and row["trust"]["done"] for row in matrix["rows"]),
                    open=sum(c["state"] == "open" for c in of_topic),
                    blocked=sum(c["state"] == "blocked" for c in of_topic),
                )

    def _pay(self) -> None:
        """Give each made-up account made-up points, ordered and ranked as the contract says.

        The points are invented and follow from no cell. Two accounts are given
        the same points, so that a rank is shared and the next one skipped.
        """
        rng = self.rng
        paid = sorted((rounded(rng.randint(40, 900)) for _ in ACCOUNTS), reverse=True)
        paid[2] = paid[1]
        paid[-1] = 0
        listed: list[Json] = []
        for index, (name, points) in enumerate(zip(ACCOUNTS, paid, strict=True)):
            pending = rounded(rng.randint(5, 120)) if index % 3 else 0
            same = listed[-1] if listed and listed[-1]["paid"] == points else None
            listed.append(
                {
                    "account": account(name),
                    "rank": same["rank"] if same else index + 1,
                    "paid": points,
                    "pending": pending,
                    "last_paid": (
                        (self.today - datetime.timedelta(days=len(ACCOUNTS) - index)).isoformat()
                        if points
                        else None
                    ),
                    "rules": split_points(points, pending, index),
                    "firsts": [],
                    "models": [],
                }
            )
        self.board["contributors"] = listed

    def files(self) -> dict[str, Json]:
        """Return every file of the made-up export by its path, each marked as made up."""
        files = {export.BOARD: self.board}
        files.update({export.cell_path(cell_id): cell for cell_id, cell in self.cells.items()})
        files.update(
            {export.matrix_path(topic, version): m for (topic, version), m in self.matrices.items()}
        )
        commit = self.board["built_from"]["ledger_commit"]
        for data in files.values():
            data["fixture"] = FIXTURE
            data["built_from"]["ledger_commit"] = commit
        return files


def write(base: Path, out: Path, places: int = PLACES, seed: int = SEED) -> int:
    """Write the made-up export into an absent or empty folder, and return how many files.

    Raises:
        DemoError: the folder holds something, or the base export cannot be copied from.
    """
    if out.exists() and any(out.iterdir()):
        raise DemoError(f"{out} is not empty")
    try:
        demo = Demo(export.load(base), places, seed)
    except export.ExportError as error:
        raise DemoError(str(error)) from error
    files = demo.files()
    for path, data in files.items():
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)
        target.write_text(text + "\n", encoding="utf-8")
    return len(files)


def main(argv: Sequence[str] | None = None) -> int:
    """Write the made-up export, and say what was written."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--base", type=Path, required=True, help="a real export folder")
    parser.add_argument("--out", type=Path, required=True, help="the folder to write, empty")
    parser.add_argument("--places", type=int, default=PLACES, help="how many places get cells")
    parser.add_argument("--seed", type=int, default=SEED, help="the seed of every choice")
    arguments = parser.parse_args(argv)
    try:
        count = write(arguments.base, arguments.out, arguments.places, arguments.seed)
    except DemoError as error:
        print(f"demo.py: {error}", file=sys.stderr)
        return 1
    print(f"{count} made-up data files written to {arguments.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
