"""Read the plain-language summaries of countries, and check each of their links.

A summary is written by hand, in `site/summaries/<place>.toml`: a title, a few
ordered steps and a closing note. It is the one place where this repository says
in words what a law says, so each step names the topics it comes from and the
articles that say it. A link is checked against the export the site is built
from: the topic must be merged for that place, and the article must be one that
the topic's rule in force cites, in the wording the file names. A law that
changes so breaks the link. The summary is then left out whole, with a warning,
until a person has read the step again, and every other page is built.
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sitelib import parts
from sitelib.export import Export


class SummaryError(Exception):
    """A summary cannot be read, or does not have the form of one."""


@dataclass(frozen=True)
class Article:
    """One article a step rests on."""

    label: str
    """What the page calls it, such as `Constitution, article 5`."""
    provision: str
    version: str
    """The day of the wording that the step was written from."""


@dataclass(frozen=True)
class Link:
    """One topic a step comes from, with the articles of it that say what the step says."""

    topic: str
    articles: tuple[Article, ...]


@dataclass(frozen=True)
class Step:
    """One step: one or two plain sentences, and what they rest on."""

    text: str
    links: tuple[Link, ...]


@dataclass(frozen=True)
class Summary:
    """The summary of one place."""

    title: str
    steps: tuple[Step, ...]
    closing: str


@dataclass(frozen=True)
class Warned:
    """Why a summary was left out of a build: its file, and one thing wrong with it."""

    name: str
    problem: str

    def annotation(self) -> str:
        """Return the line that GitHub Actions shows as a warning on the run.

        A percent sign and a line break have a meaning in such a line, and are escaped.
        """
        said = f"{self.name} is left out of the site: {self.problem}"
        said = said.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        return f"::warning file=site/summaries/{self.name},title=Summary left out::{said}"


def table(value: object, keys: set[str], where: str) -> Mapping[str, Any]:
    """Return a table that holds these keys and no other.

    Raises:
        SummaryError: it is no table, or a key is missing or not known.
    """
    if not isinstance(value, dict) or set(value) != keys:
        raise SummaryError(f"{where} must hold {', '.join(sorted(keys))} and nothing else")
    return value


def words(value: object, where: str) -> str:
    """Return a text that is not empty.

    Raises:
        SummaryError: it is no text, or an empty one.
    """
    if not isinstance(value, str) or not value.strip():
        raise SummaryError(f"{where} must be a text that is not empty")
    return value


def items(value: object, where: str) -> list[Any]:
    """Return a list that is not empty.

    Raises:
        SummaryError: it is no list, or an empty one.
    """
    if not isinstance(value, list) or not value:
        raise SummaryError(f"{where} must be a list that is not empty")
    return value


def link_of(value: object, where: str) -> Link:
    """Return one link of a step, from its table."""
    given = table(value, {"topic", "articles"}, where)
    named = given["articles"]
    if not isinstance(named, dict) or not named:
        raise SummaryError(f"{where} names no article")
    articles = []
    for key, label in named.items():
        provision, _, version = key.partition("@")
        if not provision or not version:
            raise SummaryError(f"{where}: {key} is not a provision, an @ and the day of a wording")
        articles.append(Article(words(label, f"{where}, {key}"), provision, version))
    return Link(words(given["topic"], f"{where}, topic"), tuple(articles))


def read(path: Path) -> Summary:
    """Read one summary, without a look at the data.

    Raises:
        SummaryError: the file is not TOML, or does not have the form of a summary.
    """
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise SummaryError(f"{path.name} cannot be read as TOML: {error}") from error
    given = table(data, {"title", "steps", "closing"}, path.name)
    steps = []
    for number, value in enumerate(items(given["steps"], f"{path.name}, steps"), start=1):
        where = f"{path.name}, step {number}"
        step = table(value, {"text", "links"}, where)
        links = [link_of(link, where) for link in items(step["links"], f"{where}, links")]
        steps.append(Step(words(step["text"], f"{where}, text"), tuple(links)))
    return Summary(
        title=words(given["title"], f"{path.name}, title"),
        steps=tuple(steps),
        closing=words(given["closing"], f"{path.name}, closing"),
    )


def cited(cell: Mapping[str, Any]) -> dict[tuple[str, str], Mapping[str, Any]]:
    """Return what the cell's rule in force on the day of its answer cites.

    Each citation is given by its provision and the day of its wording.
    """
    return {
        (str(cite["provision"]), str(cite["version"])): cite
        for version in cell["rule"]
        if parts.covers(version["in_force"], cell["answer"]["as_of"])
        for branch in (version["general"], *version["exceptions"])
        for cite in branch["basis"]
    }


def broken(export: Export, place: str, summary: Summary) -> list[str]:
    """Return each link of a summary that does not hold, as a line that names its step.

    A link holds where its topic is merged for the place, and the topic's rule in
    force cites the article in the wording named.
    """
    problems = []
    for number, step in enumerate(summary.steps, start=1):
        where = f"step {number}"
        for link in step.links:
            cell = export.cells.get(f"{place}:{link.topic}")
            if cell is None:
                problems.append(f"{where}: the data has no merged topic {link.topic} in {place}")
                continue
            known = cited(cell)
            problems += [
                f"{where}: the rule in force of {place}:{link.topic} does not cite "
                f"{article.provision}@{article.version} ({article.label})"
                for article in link.articles
                if (article.provision, article.version) not in known
            ]
    return problems


def load(folder: Path, export: Export) -> tuple[dict[str, Summary], list[Warned]]:
    """Return the summary of each place that has one to show, and what to warn of.

    A summary with a broken link, or of a place that has no page, is left out whole
    with a warning: a change of the data must not stop the site of every place.

    Every file is read, so that one of a wrong form fails any build. Two kinds of
    data show no summary, and their links are not checked. Made-up data says
    nothing of what a law says. An export with no merged topic of the place at all,
    such as the one in the fixture for every place but Spain, has nothing to link to.

    Raises:
        SummaryError: a file does not have the form of a summary.
    """
    pages = {e["jurisdiction"] for e in export.board["jurisdictions"] if e["own_law"]}
    merged = {str(cell["jurisdiction"]) for cell in export.cells.values()}
    found = {}
    warnings = []
    for path in sorted(folder.glob("*.toml")):
        summary = read(path)
        if path.stem not in pages:
            warnings.append(Warned(path.name, "it is of a place that has no page"))
        elif export.fixture is None and path.stem in merged:
            problems = broken(export, path.stem, summary)
            warnings += [Warned(path.name, problem) for problem in problems]
            if not problems:
                found[path.stem] = summary
    return found, warnings
