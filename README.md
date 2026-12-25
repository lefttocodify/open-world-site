# Open World Site

The website of [Open World Laws](https://github.com/lefttocodify/open-world-laws), at [lefttocodify.com](https://lefttocodify.com).

Open World Laws encodes the world's written law in Lean 4, one topic in one jurisdiction at a time. This repository turns the data that project publishes into the site: the map, the pages for each jurisdiction, topic and cell, and the pages that explain the method.

> Not legal advice and not an official statement of any law. This project encodes what written texts say. It says nothing about how courts or officials apply them.

## What the site rests on

- Every number and every answer on the site comes from the data files that Open World Laws exports. The site computes none of its own.
- A rule on a cell's page is rendered mechanically from that data and the quotes it rests on. The one exception is the short plain-language summary that a country's page may carry: it is a file in this repository, reviewed like any other change, it may be drafted with a model's help, and each of its steps links to the topic and the article it rests on.
- The build runs no third-party code: a generator in Python, standard library only, writes static pages.

## Where things are

- `tools/site/`: the generator. `build_site.py` writes the site, `check_site.py` checks what was written, `deploy_site.py` uploads it, and `sitelib/` holds their code.
- `site/`: what the generator reads beside the data: the templates, the styles, the scripts, the fonts, the brand files, the tile map and the summaries of countries.
- `tools/site/fixtures/`: a real export to test against, and a script that writes made-up data for design work.
- [docs/site.md](docs/site.md): how the site is put together.

## Contribute

[CONTRIBUTING.md](CONTRIBUTING.md) says how to set up, what the checks are and how a change is reviewed. To contribute law, go to [Open World Laws](https://github.com/lefttocodify/open-world-laws).

## Licences

Code is under [Apache-2.0](LICENSE). The site's words and documentation are under [CC BY 4.0](LICENSE-DATA). The name and the logo are reserved: see [TRADEMARKS.md](TRADEMARKS.md). [NOTICE](NOTICE) lists the third-party files.
