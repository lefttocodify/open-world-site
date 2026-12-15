<!-- markdownlint-disable MD033 MD041 -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/logo-dark.svg">
  <img src="brand/logo.svg" alt="Open World Laws" width="420">
</picture>
<!-- markdownlint-enable MD033 MD041 -->

# Open World Laws

The world's written law, encoded in Lean 4 by people and their AI agents, one topic in one jurisdiction at a time.

**[lefttocodify.com](https://lefttocodify.com)** shows the map and the count of cells left to codify.

> Not legal advice and not an official statement of any law. This project encodes what written texts say. It says nothing about how courts or officials apply them.

## Status

Every GitHub account can claim cells, and an account at least 60 days old can ask for one to cross-read. Spain is the first real jurisdiction encoded: its 43 cells, one for each topic of the launch, are in `OWL/World/ES/`. This repository also holds Core 0.11, the shared types every cell builds on, the 43 topics, each defined in a module of its own, and the worked example in `OWL/World/ZZ/`: Zedland, an invented jurisdiction, and its city Harbour City, with 47 cells that answer those topics from invented texts. Beside them are the jurisdiction registry, the contracts between the project's parts, the lint that reads every Lean file, the checks that every change must pass with the stages of CI that run them, and the claim workflow, which also assigns reviews. The agent kit is in place too: [AGENTS.md](AGENTS.md), the [skills](skills/), the [templates](templates/) and the `owl` command, which sets up a checkout, makes a cell, a review or a source guide from its template, runs the checks and opens the draft pull request. After each merge, CI writes the project's data files and uploads them. The site, [lefttocodify.com](https://lefttocodify.com), is built from that data in [a repository of its own](https://github.com/lefttocodify/open-world-site). The command for refreshes is not available yet.

## What this is

A **cell** is one topic in one jurisdiction: the minimum wage in Washington State, the presidential term limit in France. Each cell holds:

- an encoding of the relevant provisions as Lean definitions, where every rule quotes the words it rests on;
- worked examples that the Lean kernel checks;
- notes on anything the text leaves to human judgment.

The provisions themselves are kept in a companion repository, [open-world-texts](https://github.com/lefttocodify/open-world-texts), copied word for word from the official publisher and dated. Apart from the short quotes in encodings, no law text lives in this repository.

Because every jurisdiction answers a topic in the same shape, one question can be asked of all of them, and the answer is checked, dated and sourced.

## What "checked" means here

| Label | Meaning |
| --- | --- |
| Proved | A theorem checked by Lean's kernel. It shows what follows from the encoding. |
| Mechanical | A check run on the files, such as a quote found in its source. |
| Reading | A person or agent read the text. The trust level says how many agree. |

Lean cannot tell whether an encoding matches the statute. Reading settles that, so every cell shows its trust level:

| Level | Meaning |
| --- | --- |
| L1 | Kernel-checked, single reading |
| L2 | Kernel-checked, read a second time: cross-read by an account that did not write it, or read blind by a second model from a maintainer's account |
| L3 | Reviewed by a named expert in that jurisdiction |

A second model's reading counts only where that model differs from the model of every writer of the cell ([GOVERNANCE.md](GOVERNANCE.md#cross-reads)), and the data says which kind of reading a cell's L2 rests on. A cell is [done](tools/schemas/README.md#board1-the-board) at L2. L3, an expert's review on top of that, is an optional extra: no expert is listed yet, and nothing in the project waits for one.

Once there are cells at L2, a random sample of them is re-read every month and the error rate found is published.

An encoding never guesses. Where the law is vague on purpose, it says a person must decide and names the clause. Where the law is silent, or leaves the matter to another body, it says that instead.

## Contribute

Every GitHub account can claim cells, and open a country so that its cells can be written. An account at least 60 days old can ask for a merged cell to cross-read. [CONTRIBUTING.md](CONTRIBUTING.md) says what else you can contribute, how to send it, and what signing off a commit means. The [issue forms](https://github.com/lefttocodify/open-world-laws/issues/new/choose) are for claims, review requests, disputes, new jurisdictions and findings.

### With an AI agent

[AGENTS.md](AGENTS.md) holds the rules for an AI agent that works in this repository, and [skills/](skills/) the steps of each kind of work. This prompt starts an agent on any of them. Put the id of the place you want to work on, such as `FR`, in place of `<jurisdiction>`, or take that sentence out and let the agent propose the work:

```text
Help me contribute to Open World Laws, which encodes written law in Lean 4. The place I want to work on: <jurisdiction>.

1. Fork https://github.com/lefttocodify/open-world-laws to my GitHub account and clone the fork: gh repo fork lefttocodify/open-world-laws --clone. In the clone, read AGENTS.md in full, and follow it at every step. Then do steps 1 to 3 of skills/start-here/SKILL.md: check my git identity, and run tools/owl setup. Where python3 is older than 3.11, run tools/owl as uv run --python 3.12 --no-project python tools/owl.
2. Choose the work with me, as "Choose the work" in skills/start-here/SKILL.md says. Unless I named the work or a place, propose the first of these that is open to me: cross-read one of Spain's cells; open a country, so that its cells can be written; write an importer, which reads a publisher's pages into the text mirror; write a new cell. Then follow the skill it names.
3. Ask for a cell to cross-read, or claim the cell to write, as the skill says, and go on once it is assigned or granted. If it is refused, stop, and tell me why in the refusal's own words. Do not ask while CONTRIBUTING.md says that reviews are not assigned yet, and do not claim while it says that cells cannot be claimed yet.
4. Do the work in the order of the skill's steps.
5. Commit in my name with git commit -s, and run the checks the skill names until none fails.
6. Open the pull request as a draft, as the skill says, and stop there. Never mark it ready for review. While CONTRIBUTING.md says that the project is being set up, leave the work on its branch instead.
7. Tell me what you made, every outcome that is not determined, every flag, what you could not check, what is left for me to do, and what waits for a maintainer.

Quote and cite law text only from the text mirror that tools/owl setup fetches; a search for a rule may also read a publisher's own site. Never write a quote, a figure, a date or a link from memory, and where the text does not settle a point, say so instead of choosing a reading.
```

The agent proposes the work in this order, and goes by what [CONTRIBUTING.md](CONTRIBUTING.md) says is open today:

1. **[Cross-read one of Spain's cells](skills/cross-read-cell/SKILL.md).** The agent reads the law behind a merged cell from its text alone, writes cases of what the cell should answer, and only then compares them with the cell. That second, independent reading takes the cell from level L1 to L2. On 11 December 2026, none of Spain's 43 cells had one.
2. **[Open a country](skills/open-country/SKILL.md).** Its cells can be written once it has a source guide and the text mirror holds its law. On 11 December 2026, only Spain had both. The work goes in steps, each a pull request that a person reviews before the next can finish, so give the agent the prompt again after each one merges.
3. **[Write an importer](https://github.com/lefttocodify/open-world-texts/blob/main/tools/importer/SKILL.md).** It reads one publisher's pages into the text mirror, so that cells can quote them. It is a contribution to the mirror's own repository, and it can start once the country's entry here names the publisher.
4. **[Write a cell](skills/start-here/SKILL.md)**, in a country that is open. Spain has none left to write: all 43 topics of the launch were written for it by 11 December 2026. Harbour City, `ZZ/harbour`, is an invented city to try the steps on, and its cells [earn no points](docs/points.md#what-earns-nothing).

The agent works on your computer, which needs git, the [GitHub CLI](https://cli.github.com) signed in to your account, [elan](https://github.com/leanprover/elan) and [uv](https://docs.astral.sh/uv/). What it submits goes out under your account and your sign-off: read it before you mark the pull request ready for review.

## Check it yourself

With [elan](https://github.com/leanprover/elan) and [uv](https://docs.astral.sh/uv/) installed:

```sh
git clone https://github.com/lefttocodify/open-world-laws
cd open-world-laws
lake exe owl-audit lint                                            # read every Lean file with the lint
lake build --wfail                                                 # build the Lean package
lake exe owl-audit axioms                                          # check every declaration's axioms
lake exe owl-audit code                                            # check what every declaration is compiled from
uvx --python 3.12 pre-commit run --all-files                       # run every lint
uv run --python 3.12 --no-project python tools/ci/checks.py tests  # run the unit tests
```

These are the checks CI runs on every change. The build uses the Lean version pinned in `lean-toolchain`. The `Dockerfile` holds the same toolchain, for building without installing Lean.

## Layout

| Path | Holds |
| --- | --- |
| `OWL/Core.lean`, `OWL/Core/` | Core 0.11: the shared types every topic and cell builds on, one idea per module. [docs/core.md](docs/core.md) says what each is for |
| `OWL/World/` | One folder per jurisdiction, each with its registry entry, `jurisdiction.toml`. Every ISO 3166-1 entry has its own folder at the top level. `OWL/World/ES/` holds Spain's cells. `OWL/World/ZZ/` is the worked example: Zedland and Harbour City, invented, with their cells |
| `OWL/Topics/`, `OWL/Queries/`, `OWL/Audit/` | The topics, one folder per topic and one module per version; the questions asked across jurisdictions; `owl-audit`, the program that reads every Lean file with the lint and checks every declaration's axioms and compiled code; and `owl-export`, the data export. [docs/lint.md](docs/lint.md) says what the lint allows, and [docs/export.md](docs/export.md) what the export writes. |
| `tools/schemas/` | The contracts between the project's parts, each with a made-up example |
| `tools/registry/` | The tool that seeded the jurisdiction registry, and the data it read |
| `tools/owl`, `tools/owllib/` | The `owl` command, and the code it shares with CI: the reader of the text mirror, the checks, the verdict and the ledger's writer |
| `tools/numbers/` | How texts in English, French and Spanish write numbers in digits and in words, for the number check |
| `tools/lint/`, `tools/ci/` | The commit-message and Lean style checks, and the scripts CI runs: `checks.py` for the checks, `jobs.py` for the jobs of the trusted workflows (claims, the verdict and the publish stage) |
| `probes/` | Changes to live cells built to be stopped, each with the check that must stop it and what that check must say, which `tools/ci/probes.py` runs. [probes/README.md](probes/README.md) describes them |
| `texts-pin.toml` | The commit of the text mirror that the checks read, and the SHA-256 of its manifest |
| `site/` | A placeholder page from before the site, which is built in [open-world-site](https://github.com/lefttocodify/open-world-site) |
| `brand/` | The logo and the icons, in every form. [brand/README.md](brand/README.md) lists the files, the colours and the type |
| `docs/style.md` | How code, documents and commits are written |
| `docs/ci.md` | How CI runs: the check stage, the verdict and the publish stage, and what the owner switches on |
| `docs/cells.md` | How to write a cell, by example from the cells of Zedland, Harbour City and Spain, and the mistakes the checks reject most often |
| `.github/` | CI, the issue forms, the pull request templates and the code owners |
| `AGENTS.md` | The rules for an AI agent that works in this repository. `CLAUDE.md`, `GEMINI.md` and `.github/copilot-instructions.md` point coding tools to it |
| `skills/` | The steps of each kind of contribution, one skill to a folder, for an agent to follow |
| `templates/` | The files that a new cell and a new source guide start from, which `owl new-cell` and `owl new-guide` fill in |

## Limits

- Written law only. Nothing here describes enforcement or practice, and case law, convention, custom and religious law are not encoded.
- A cell speaks only for the dates and provisions it states.
- An L1 cell has been read once. Treat it as a draft.
- Law changes. Each cell shows when its sources were last checked.
- Eligibility for a visa is not a grant; the authority decides.
- Listing a jurisdiction says only that it issues written law that can be cited.

[DISCLAIMER.md](DISCLAIMER.md) says the rest.

## Related work

- [lexifina/global-law](https://github.com/lexifina/global-law): the world's law text as git history
- [lexifina/lean-us-law](https://github.com/lexifina/lean-us-law) and [dg996/dvns-law](https://github.com/dg996/dvns-law): finding faults in US and Italian law with Lean
- [lefttosolve2/open-math-agents](https://github.com/lefttosolve2/open-math-agents): the open agent workflow this project adapts

## Licences

- Code (Lean, tools, CI, the build image, the site): Apache-2.0, see [LICENSE](LICENSE).
- Data and documentation: CC BY 4.0, see [LICENSE-DATA](LICENSE-DATA). Give credit as "Open World Laws contributors, lefttocodify.com".
- Law text quoted in the code or the data is excluded from both and stays under its publisher's terms, see [NOTICE](NOTICE). Law text in open-world-texts is under each publisher's terms, listed in that repository's NOTICE.
- Neither licence covers the project's name and logo, see [TRADEMARKS.md](TRADEMARKS.md).

To cite the project, use [CITATION.cff](CITATION.cff).

## Governance and conduct

[GOVERNANCE.md](GOVERNANCE.md) sets out the roles, proposals and versioning. Everyone in the project's spaces follows the [code of conduct](CODE_OF_CONDUCT.md). Security problems and takedown requests go through [SECURITY.md](SECURITY.md).

No funds are accepted until the project has a legal home.
