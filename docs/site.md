# How the site is put together

This page is for someone who changes the site. It says what the site reads, how it is built, and what its design rests on, so that a change keeps the parts in step.

## What it reads

The site is built from one folder of data files, written by the export of [lefttocodify/open-world-laws](https://github.com/lefttocodify/open-world-laws): `board.json`, one file for each merged cell under `cells/`, and one file for each topic version under `matrix/`. Their shapes are fixed by the contracts `board/1`, `cell/1` and `matrix/1`, whose schemas are copied in [tools/site/schemas/](../tools/site/schemas/README.md).

Three rules follow from that, and the tests hold the site to them:

- Every number on a page is a number the export wrote. The site adds nothing up, and where the export gives `null`, as it does for claims before they open, the page says that the number is not known and shows no zero.
- A jurisdiction without a merged cell for a topic has no answer. It is drawn as an unlit dot and never as "no".
- Zedland and Harbour City are invented. They are on no map and in no count, and every page of theirs says so.

The site also serves the folder itself, under `data/`, and each page that shows data links to the file behind it with the licence and the credit line.

## How it is built

`tools/site/build_site.py --data EXPORT --out OUT` writes the whole site as static files. It is Python with the standard library only, and it runs no other code. The pages link to each other with relative links, so the folder opens from any file server, at any path.

| Part | Where | What it does |
| --- | --- | --- |
| Reading the data | `sitelib/export.py` | Loads the folder and refuses one whose files disagree with its board |
| Writing HTML | `sitelib/markup.py` | `h()` builds elements and escapes every string from the data; `fill()` fills a template |
| Words for values | `sitelib/values.py`, `sitelib/show.py` | Show a value by its shape: an amount, a duration, a choice, an outcome |
| Parts of an answer | `sitelib/facets.py` | Finds the parts of a topic's answer that can be compared |
| The dots | `sitelib/dots.py`, `sitelib/tilemap.py` | The glyph of each state, the lit colour, the map of tiles |
| The page shell | `sitelib/shell.py`, `site/templates/page.html` | The head, the menu, the footer with the notice |
| The pages | `sitelib/pages/` | One module for each kind of page |
| Checking the result | `sitelib/audit.py`, `check_site.py` | Broken links, pages over the size budget, broken HTML |

The styles in `site/assets/css/` are joined into one file in a fixed order: `tokens.css`, `base.css`, `dots.css`, then the pages. The scripts in `site/assets/js/` are plain modules, served as they are. No library is used, and nothing is fetched from another site when a page loads.

Every page is whole without its scripts: the counts, the map, the tables and the quotes are in the HTML. The scripts add motion, the copy button, the search for a place, and the sorting and linking on Compare.

## The map of tiles

The home page is the logo made real: one dot for each jurisdiction, with no borders. The places of the dots are computed, not drawn. `site/map/coordinates.json` holds one point for each jurisdiction, from Wikidata. `tools/site/make_tiles.py` projects the points, spreads them, and gives each jurisdiction the nearest free square of a grid of 38 by 20, at the least total distance, and writes `site/map/tiles.json`. A jurisdiction that the registry gains needs a line in the coordinates and one run of that script: the build stops, and says so, when an entry of the board has no tile.

## The dot language

The geometry comes from the logo's own generator: a grid of dots on a disc, unlit dots small and lit dots large, lit below a rising curve.

- **A jurisdiction's dot** is unlit until a topic of its is done. Then it is lit, and its size grows with the share of its launch topics that are done, as the export's `progress` gives it.
- **The lit colour** of a dot comes from where the dot is, on one gradient that runs from the lower left to the upper right, violet to magenta to orange, as in the logo. Colour is not a second scale: the size says how much, and the gradient says only "lit".
- **The gradient is kept for lit things**: progress, and the one primary action of a page. Compare is drawn in ink, because its marks say what a law's text says, which is not progress.

A cell has one of the states below. Each has one glyph, told apart by shape as well as by colour, and one label that is never shortened to a claim it does not support.

| State | Glyph | Label |
| --- | --- | --- |
| `open` | A small unlit dot | Open |
| `blocked` | A ring struck through | Blocked |
| `merged` | A dashed ring in ink | Merged, level not recorded yet |
| `L1` | A violet ring | L1 · Kernel-checked, single reading |
| `L2` | A magenta ring with a core | L2 · Kernel-checked, two independent readings |
| `L3` | An orange disc | L3 · Reviewed by a named expert |

`merged` is the state the export gives a merged cell while the ledger holds no level for it. Flags and marks, such as `stale` or `provisional`, are small badges beside the glyph and never a state of their own.

## Type

Instrument Serif sets the headlines and the large numbers, Instrument Sans the interface, and JetBrains Mono the labels, the counts and the line to copy. All three are served from the site, with their licences beside them.

## Motion

Things that move travel on a spring, and only opacity fades on a plain curve. The three springs are easing curves in `tokens.css`. Each motion says one thing:

| Motion | What it says |
| --- | --- |
| The map opens from the logo's disc, once in a visit | The logo is a picture of this map |
| A dot swells under the pointer, and its neighbours with it | This is the place you are about to name |
| The dot of a place travels from the map to the head of its page, and the dot of a cell from the place's grid to the cell's page | It is the same thing, seen closer |
| A place's grid of topics unfolds from its dot | The place is made of these cells |
| The digits of the headline roll from the total down to what is left | What is left is the total less what is done |
| On Compare, the dots come down from the map into the chart | Each mark in the chart is one of those places |
| The lit dot of the copy button floods the button | The line is copied |

Nothing loops. A visitor who asks for reduced motion gets every page at rest, with the same content. What travels is animated with `transform` alone, and what appears with `opacity`. The only other transitions are the colour of a link or a control under the pointer.

## Checks

- `uvx --python 3.12 pre-commit run --all-files` runs the style kit and Biome, which formats and lints the CSS and the JavaScript at one pinned version. One Biome rule is off, `noDescendingSpecificity`: the styles are ordered by part of the page, which that rule reads as a mistake.
- `python tools/run_tests.py` runs every test. The site's tests build the site from the real export in the fixture and from made-up data, and run `sitelib/audit.py` on both.
- `python tools/site/check_site.py OUT` runs the same check on any built folder.
