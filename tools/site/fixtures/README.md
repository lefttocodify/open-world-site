# Data the tests and the design work read

Nothing in this folder is published by any job.

## `real-export.tar.gz`

An export folder as the real export of [lefttocodify/open-world-laws](https://github.com/lefttocodify/open-world-laws) wrote it: `board.json`, 49 cell files and 43 matrix files, under the contracts `board/1`, `cell/1` and `matrix/1`. It is packed because the board alone is several megabytes of JSON.

- Written at the commit `42074c72a8499f304048dc767fcc85ee21383d1c` of that repository, with the text mirror pinned at `f0969ee5be892783924d99e083a30c14e62a50da` and no ledger.
- Written by `python tools/ci/jobs.py data --out OUT --inputs IN --cache CACHE` in that repository, and packed by `python tools/site/fixtures/pack.py pack OUT` in this one. Packing the same folder again gives the same bytes.
- 47 of its cells are cells of Zedland or of Harbour City, which are invented. The other two are Spain's, the first of a real jurisdiction: `ES:gov.head-of-state.selection` and `ES:gov.head-of-state.term-limit`. They are merged with no level, since the laws repository keeps no ledger yet, so no topic of Spain's is done and the site draws Spain as a ring.
- The sources of Spain's two cells are articles of its Constitution, which have no heading, so each has a `title` of `null`.

To read it, unpack it: `python tools/site/fixtures/pack.py unpack FOLDER`.

Replace it when a contract changes or when the export gains something the site should show: run the export at a newer commit, pack it, and change the two commits above. A test fails while they differ from what the files themselves say.

## `demo.py`

Writes a made-up export folder from a real one, so that the pages can be judged with data in them: some places partly lit, cells at each level, each kind of answer and of no answer.

```sh
python tools/site/fixtures/pack.py unpack /tmp/real-export
python tools/site/fixtures/demo.py --base /tmp/real-export --out /tmp/demo-export
python tools/site/build_site.py --data /tmp/demo-export --out /tmp/demo-site
```

Every file it writes says in its field `fixture` that it is made up, and every page built from it carries a banner that says so. The levels, flags, claims, accounts, dates and counts are invented. A cell outside Zedland is Zedland's invented cell copied under another place's name with the numbers and choices in its answer changed, so no page built from it says what any law says. A cell of a real place that the real export holds is left out of the made-up one, and its place is as any other: no real law stands under a made-up level or a made-up account.
