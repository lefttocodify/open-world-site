# Data the tests and the design work read

The deploy builds the site from the export in this folder only while the repository variable `SITE_DATA_URL` is not set. Once it is, the deploy fetches the export from the address the variable names, and this folder is what the tests, the checks of a pull request and the design work read.

## `real-export.tar.gz`

An export folder as the real export of [lefttocodify/open-world-laws](https://github.com/lefttocodify/open-world-laws) wrote it: `board.json`, 90 cell files and 43 matrix files, under the contracts `board/1`, `cell/1` and `matrix/1`. It is packed because the board alone is several megabytes of JSON.

- Written at the commit `87b0c110c587e2ebf330f6565828e5dae55721d8` of that repository, with the text mirror pinned at `3fdee38f491cb7ccd15c89c5ab3453d89e12bc2a` and no ledger.
- Written by that repository's own `data` job, which runs `python tools/ci/jobs.py data` after each merge to its `main`, and kept as the artifact `data` of [the run of its Publish workflow at that commit](https://github.com/lefttocodify/open-world-laws/actions/runs/48896677453). Packed by `python tools/site/fixtures/pack.py pack OUT` in this repository. Packing the same folder again gives the same bytes.
- 47 of its cells are cells of Zedland or of Harbour City, which are invented. The other 43 are Spain's, the first of a real jurisdiction: one for each topic of the launch. They are merged with no level, since the laws repository keeps no ledger yet, so no topic of Spain's is done and the site draws Spain as a ring.
- 28 of Spain's cells list a review, and each of those reviews is a dual-model reading: 27 cells list one and `ES:gov.legislature.dissolution` lists two. Zedland's minimum wage lists a cross-read. No other cell lists a review.
- No file in it says what a level rests on, in `rests_on`, or whether a dual-model reading raises its revision, in `raises`: the export at that commit was written before the contracts had the keys. The made-up export below gives every cell the first, and the tests give both to one of Spain's cells themselves.
- No source in it is held as first published, since the mirror at that pin marks none. The tests give a source that key themselves.
- No source in it names the account that asked the text mirror for its text, in `requested_by`: the export at that commit was written before `cell/1` had the key. The made-up export below gives sources that key, and the tests give it to a source of one of Spain's cells themselves.
- Many of Spain's sources have a `title` of `null`. Every source of `ES:gov.head-of-state.selection` and of `ES:gov.head-of-state.term-limit` is an article of the Constitution, which has no heading.

To read it, unpack it: `python tools/site/fixtures/pack.py unpack FOLDER`.

Replace it when a contract changes or when the export gains something the site should show: take the export of a newer commit, pack it, and change the two commits and the run above. A test fails while they differ from what the files themselves say.

## `demo.py`

Writes a made-up export folder from a real one, so that the pages can be judged with data in them: some places partly lit, cells at each level, each kind of answer and of no answer.

```sh
python tools/site/fixtures/pack.py unpack /tmp/real-export
python tools/site/fixtures/demo.py --base /tmp/real-export --out /tmp/demo-export
python tools/site/build_site.py --data /tmp/demo-export --out /tmp/demo-site
```

Every file it writes says in its field `fixture` that it is made up, and every page built from it carries a banner that says so. The levels, flags, claims, accounts, dates and counts are invented. So is the account that asked the text mirror for a source's text: two sources of each three name one, in `requested_by`, and the others name none. So is what a level rests on, in `rests_on`. Of the cells at L2, about a third rest on a cross-read, a third on a dual-model reading that raises them, and a third have both, and then rest on the cross-read. About one cell at L1 in six has a dual-model reading that does not raise it, since it is by the author's own model. A cell outside Zedland is Zedland's invented cell copied under another place's name with the numbers and choices in its answer changed, so no page built from it says what any law says. A cell of a real place that the real export holds is left out of the made-up one, and its place is as any other: no real law stands under a made-up level or a made-up account.

## `audits/`

A small audit of Spain, cut from the release [`ES-2026-12-24-9`](https://github.com/lefttocodify/open-world-audits/releases/tag/ES-2026-12-24-9) of lefttocodify/open-world-audits. It holds the first eight findings of each kind, by what a finding rests on and by how it stands on the day of the run, and each is the release's own line. The summary is the release's own, with its counts of findings changed to those of the 40 that are kept. The tests and the checks of a pull request read it. A deploy never does: it fetches the newest release.

To cut it again from a newer release, fetch the audits and run the cut, then change the tag above. A test fails while it differs.

```sh
python tools/site/fetch_audits.py --repo lefttocodify/open-world-audits --out /tmp/audits
python tools/site/fixtures/audit.py cut --audit /tmp/audits/ES
```

No finding of that release is checked. `python tools/site/fixtures/audit.py made-up --out /tmp/made-up-audits` writes an audit of invented laws with invented readings of them, for `build_site.py --audits` beside the made-up export: no real law stands under an invented reading.
