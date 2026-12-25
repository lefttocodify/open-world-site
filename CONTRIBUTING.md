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

- **One code style.** `uvx --python 3.12 pre-commit run --all-files` runs every lint hook. [docs/style.md](docs/style.md) gives the rules, which this repository shares with the other Open World Laws repositories. One hook is this repository's own: [Biome](https://biomejs.dev), at one pinned version, formats and lints the site's CSS and JavaScript.
- **Self-contained commits.** Each commit does one thing and passes the checks on its own. Its message follows [docs/style.md](docs/style.md).
- **Tests.** `uv run --python 3.12 --no-project python tools/run_tests.py` runs every unit test. A test lives in a folder named `tests` beside the code it tests, and the command finds every such folder. The site's tests build the whole site twice, from the real export in the fixture and from made-up data, and check every link, every page's weight and the form of its HTML.

CI runs the same checks on every pull request. A maintainer reviews and merges it.

## Build the site

The generator needs Python 3.12 and nothing else. It reads a folder of exported data files and writes a folder of static files:

```sh
python tools/site/fixtures/pack.py unpack /tmp/real-export
python tools/site/build_site.py --data /tmp/real-export --out /tmp/site --audits tools/site/fixtures/audits
python -m http.server --directory /tmp/site
```

That builds the site from the fixture, which is the real export at one commit: it holds the cells of one real place, Spain, and a small part of its audit. To see the pages with data in them, build from made-up data, which every page then says it is: [tools/site/fixtures/README.md](tools/site/fixtures/README.md) gives the commands. [docs/site.md](docs/site.md) says how the site is put together and what its design rests on.

## What the site may say

- Every number and every answer comes from the exported data. Do not compute or write one by hand.
- Do not write prose about what a law says, except in the summary of a country. A cell's page shows the rule as the data gives it, beside its quote.
- A summary, in `site/summaries/`, says only what the articles it links to say, in plain words and with no opinion. Where a topic leaves a point open, the summary says that it is open. [docs/site.md](docs/site.md#the-summary-of-a-country) gives its form.
- Every page carries the notice in [DISCLAIMER.md](DISCLAIMER.md).
