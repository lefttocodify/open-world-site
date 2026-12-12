"""Write `/join.txt`, the file an agent reads, from copies of two files of the laws repository.

The line a person gives their agent is "Read …/join.txt and follow it". What that
file says must be what the laws repository says, so it is not written here: it
is the prompt from that repository's README and its AGENTS.md, copied without
change at a commit that `site/join/source.json` records, under a few lines that
say what the file is.

The site is built in one of three states of joining, `closed`, `invited` or
`open`. While joining is closed or by invitation, the file begins by saying so,
above everything else, and tells the agent what not to do yet. The copied texts
stay as they are below it.

The copies are checked twice. A build refuses copies that are not the files the
record names, by their SHA-256. And `tools/site/refresh_join.py --check` compares
them with a checkout of the laws repository, which is how CI finds that the two
have drifted apart.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

FILES = {"AGENTS.md": "laws-agents.txt", "README.md": "laws-readme.txt"}
"""Each file of the laws repository that is copied, and the name of its copy."""
RECORD = "source.json"
HEADING = "### With an AI agent"
FENCE = "```"
RULE = "-" * 72

CLOSED, INVITED, OPEN = "closed", "invited", "open"
JOINING = (CLOSED, INVITED, OPEN)
"""The states of joining a site can be built in. The pages and `/join.txt` both say which."""
PILOT = "The pilot is running."
PILOT_MEANS = (
    "The first country is being written now, by the project itself. Joining opens with the beta."
)
"""What a site says while joining is closed. The pages and `/join.txt` say it in these words."""
BY_INVITATION = "Joining is by invitation for now."
"""What a site says while joining is by invitation."""


class JoinError(Exception):
    """The copies cannot be used, or the README holds no prompt where it is looked for."""


@dataclass(frozen=True)
class Source:
    """The two copied files, and where they were copied from."""

    repo: str
    commit: str
    agents: str
    readme: str


def sha256(text: str) -> str:
    """Return the SHA-256 of a text, as the record holds it."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read(folder: Path) -> Source:
    """Read the copies and their record.

    Raises:
        JoinError: a file is missing, or a copy is not the file the record names.
    """
    try:
        record = json.loads((folder / RECORD).read_text(encoding="utf-8"))
        texts = {name: (folder / copy).read_text(encoding="utf-8") for name, copy in FILES.items()}
    except (OSError, ValueError) as error:
        raise JoinError(f"the copies in {folder} cannot be read: {error}") from error
    for name, text in texts.items():
        if record.get("sha256", {}).get(name) != sha256(text):
            raise JoinError(
                f"{folder / FILES[name]} is not the {name} that {RECORD} records: "
                "run tools/site/refresh_join.py"
            )
    return Source(
        str(record["repo"]), str(record["commit"]), texts["AGENTS.md"], texts["README.md"]
    )


def prompt(readme: str) -> str:
    """Return the prompt for an agent: the first fenced block under the README's heading for it.

    Raises:
        JoinError: the README has no such heading, or no block under it.
    """
    lines = readme.splitlines()
    try:
        start = lines.index(HEADING)
        opened = next(index for index in range(start, len(lines)) if lines[index].startswith(FENCE))
        closed = next(index for index in range(opened + 1, len(lines)) if lines[index] == FENCE)
    except (ValueError, StopIteration) as error:
        raise JoinError(f"the README has no prompt under the heading {HEADING!r}") from error
    if any(line.startswith("#") for line in lines[start + 1 : opened]):
        raise JoinError(f"the README has no prompt under the heading {HEADING!r}")
    return "\n".join(lines[opened + 1 : closed])


def first_words(source: Source, joining: str) -> list[str]:
    """Return the lines that stand above everything else while joining is not open to all."""
    follow = f"https://github.com/{source.repo}"
    if joining == CLOSED:
        return [
            "Joining is not open yet. Do not claim a cell.",
            "",
            PILOT,
            PILOT_MEANS,
            "Until then, do not claim a cell, and do not open a pull request for one.",
            "Tell your person that joining is not open yet, and that they can follow the",
            f"project at {follow}.",
            "The rest of this file is what an agent is asked to do once joining opens.",
            "Read it if your person wants to know what that is, and do not act on it yet.",
            "",
            RULE,
            "",
        ]
    if joining == INVITED:
        return [
            f"{BY_INVITATION} Ask before you claim a cell.",
            "",
            "Ask your person whether their GitHub account has been invited to write cells.",
            "If it has not, do not claim a cell: tell them that joining is by invitation for",
            f"now, and that they can follow the project at {follow}.",
            "If it has, go on with the rest of this file.",
            "",
            RULE,
            "",
        ]
    return []


def text(source: Source, joining: str) -> str:
    """Return the whole of `/join.txt`, for one of the states of joining."""
    head = [
        *first_words(source, joining),
        "Open World Laws: how an agent joins",
        "",
        "This file is for an AI agent whose person asked it to read this address and follow it.",
        f"Below these lines it holds two texts of {source.repo},",
        f"copied without change at commit {source.commit}:",
        "the prompt from README.md, and AGENTS.md.",
        "Where this file and the repository disagree, the repository is right.",
        "",
        "If your person named a jurisdiction, such as 'for the jurisdiction ES',",
        "use it where the prompt says <jurisdiction>.",
        "If they named a cell, such as 'for the cell ES:labor.minimum-wage',",
        "that cell is the work they named, and its jurisdiction the place: write it.",
        "If they named neither, read the prompt without its sentence that names a place,",
        "and propose the work as its step 2 says.",
        "",
        RULE,
        "The prompt, from README.md",
        RULE,
        "",
        prompt(source.readme),
        "",
        RULE,
        "AGENTS.md, which the prompt tells you to read in full.",
        "Its links are relative to the root of the repository.",
        RULE,
        "",
    ]
    return "\n".join(head) + source.agents


def differences(folder: Path, laws: Path) -> list[str]:
    """Return what differs between the copies and a checkout of the laws repository."""
    found = []
    for name, copy in FILES.items():
        try:
            theirs = (laws / name).read_text(encoding="utf-8")
            ours = (folder / copy).read_text(encoding="utf-8")
        except OSError as error:
            found.append(f"{name} cannot be compared: {error}")
            continue
        if theirs != ours:
            found.append(f"{name} of the laws repository is not the copy in {folder / copy}")
    return found


def refresh(folder: Path, laws: Path, repo: str, commit: str) -> None:
    """Copy the two files from a checkout of the laws repository, and record where from.

    Raises:
        JoinError: a file cannot be read, or the README holds no prompt.
    """
    try:
        texts = {name: (laws / name).read_text(encoding="utf-8") for name in FILES}
    except OSError as error:
        raise JoinError(f"{laws} cannot be read: {error}") from error
    prompt(texts["README.md"])
    folder.mkdir(parents=True, exist_ok=True)
    for name, copy in FILES.items():
        (folder / copy).write_text(texts[name], encoding="utf-8")
    record = {
        "repo": repo,
        "commit": commit,
        "sha256": {name: sha256(texts[name]) for name in sorted(FILES)},
    }
    (folder / RECORD).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
