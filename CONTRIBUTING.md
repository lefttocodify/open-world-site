# Contributing

Thank you for helping. This page says what you agree to when you contribute, how to set up, and what a change must pass.

## What you agree to

- Your contribution is offered under the licences in [NOTICE](NOTICE): code under Apache-2.0, words and documentation under CC BY 4.0.
- Every commit carries a sign-off line, `Signed-off-by: Your Name <you@example.org>`, which `git commit -s` adds. It says that you have the right to submit the work, under the [Developer Certificate of Origin](https://developercertificate.org/).
- The [code of conduct](CODE_OF_CONDUCT.md) applies everywhere in the project.

## Set up

You need git and [uv](https://docs.astral.sh/uv/). Then install the hooks:

```sh
uvx --python 3.12 pre-commit install
```

## What a change must pass

- **One code style.** `uvx --python 3.12 pre-commit run --all-files` runs every lint hook. [docs/style.md](docs/style.md) gives the rules, which this repository shares with the other Open World Laws repositories.
- **Self-contained commits.** Each commit does one thing and passes the checks on its own. Its message follows [docs/style.md](docs/style.md).
- **Tests.** `uv run --python 3.12 --no-project python -m unittest discover -s tools/lint/tests` runs the unit tests.

CI runs the same checks on every pull request. A maintainer reviews and merges it.

## What the site may say

- Every number and every answer comes from the exported data. Do not compute or write one by hand.
- Do not write prose about what a law says. A cell's page shows the rule as the data gives it, beside its quote.
- Every page carries the notice in [DISCLAIMER.md](DISCLAIMER.md).
