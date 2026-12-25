# How the site is put together

This page is for someone who changes the site. It says what the site reads, how it is built, and what its design rests on, so that a change keeps the parts in step.

## What it reads

The site is built from one folder of data files, written by the export of [lefttocodify/open-world-laws](https://github.com/lefttocodify/open-world-laws): `board.json`, one file for each merged cell under `cells/`, and one file for each topic version under `matrix/`. Their shapes are fixed by the contracts `board/1`, `cell/1` and `matrix/1`, whose schemas are copied in [tools/site/schemas/](../tools/site/schemas/README.md).

The laws repository writes the folder after each merge to its `main`, and serves it at a public address. A deploy fetches it from there, as [Where the data comes from](#where-the-data-comes-from) says. The tests and the checks of a pull request read a copy of it, kept in [tools/site/fixtures/](../tools/site/fixtures/README.md).

Three rules follow from that, and the tests hold the site to them:

- Every number on a page is a number the export wrote. The site adds nothing up, and where the export gives `null`, as it does for the count of claims, the page says that the number is not known and shows no zero.
- A jurisdiction without a merged cell for a topic has no answer. It is drawn as an unlit dot and never as "no".
- Zedland and Harbour City are invented. They are on no map and in no count, and every page of theirs says so.

Beside the export, the site reads the audits of whole law collections, which are releases of [lefttocodify/open-world-audits](https://github.com/lefttocodify/open-world-audits). [Statute health](#statute-health) says what it shows of them.

The site also serves the folder of the export itself, under `data/`, and each page that shows data links to the file behind it with the licence and the credit line.

## How it is built

`tools/site/build_site.py --data EXPORT --out OUT` writes the whole site as static files. It is Python with the standard library only, and it runs no other code. The pages link to each other with relative links, so the folder opens from any file server, at any path.

| Part | Where | What it does |
| --- | --- | --- |
| Reading the data | `sitelib/export.py` | Loads the folder and refuses one whose files disagree with its board |
| Fetching the data | `sitelib/fetch.py`, `sitelib/contracts.py`, `fetch_export.py` | Reads an export from its public address, and refuses one that breaks a contract or is not whole |
| Reading the audits | `sitelib/health.py`, `sitelib/tuples.py` | Reads each audit and refuses one whose files break a contract or disagree |
| Fetching the audits | `sitelib/releases.py`, `fetch_audits.py` | Finds the newest release for each audited place and downloads two files of it |
| Reading the summaries | `sitelib/summaries.py` | Reads the plain-language summary of each country that has one, and leaves out one with a broken link |
| Writing HTML | `sitelib/markup.py` | `h()` builds elements and escapes every string from the data; `fill()` fills a template; `web_link()` writes a link whose target comes from the data |
| Words for values | `sitelib/values.py`, `sitelib/show.py` | Show a value by its shape: an amount, a duration, a choice, an outcome |
| Parts of an answer | `sitelib/facets.py` | Finds the parts of a topic's answer that can be compared |
| The dots | `sitelib/dots.py`, `sitelib/tilemap.py`, `sitelib/landmap.py` | The glyph of each state, the lit colour, the map of tiles and the land behind it |
| The page shell | `sitelib/shell.py`, `site/templates/page.html` | The head, the menu, the footer with the notice and the contact address |
| The pages | `sitelib/pages/` | One module for each kind of page, and one for the page of an address with no page |
| The file an agent reads | `sitelib/join.py`, `refresh_join.py`, `site/join/` | Writes `/join.txt` from copies of the laws repository's prompt and AGENTS.md |
| Checking the result | `sitelib/audit.py`, `check_site.py` | Broken links, pages over the size budget, broken HTML |
| What the host sends | `sitelib/headers.py` | Writes `_headers`: the content security policy, and long caching for the versioned folders |
| Deploying | `sitelib/upload.py`, `sitelib/blake3.py`, `deploy_site.py` | Uploads a built folder to Cloudflare Pages and reads it back |
| Whether to deploy | `sitelib/live.py`, `check_live.py` | Asks whether the live site was built from this commit, serves the newest board and shows the newest audits |

The styles in `site/assets/css/` are joined into one file in a fixed order: `tokens.css`, `base.css`, `dots.css`, then the pages, `home.css`, `pages.css`, `more.css` and `health.css`. The scripts in `site/assets/js/` are plain modules, served as they are. In the built folder the stylesheet, the scripts and the land are under `assets/<version>/`, and the fonts under `fonts/<version>/`. Each version is a hash of what the folder holds, so a file at such an address never changes: a build with other content has another address, and a browser can keep the file for a year. No library is used, and nothing is fetched from another site when a page loads.

Every page is whole without its scripts: the counts, the map, the tables and the quotes are in the HTML. The scripts add motion, the copy button, the search for a place, and the sorting and linking on Compare.

A link whose target comes from a data file, such as a source's official page, is written as a link only where the target begins with `https://` or `http://`. Any other target is shown as text. A link in an author's notes follows the same rule.

A site built from made-up data says so on every screen: a banner stays at the top of the window as the page scrolls, and each page's title begins with "Made-up data". The build decides this from the `fixture` field of the data, and a real export has no such field.

## Whether joining is open

A site is built in one of three states of joining, named to the build with `--joining`:

| State | The line | The primary action | What `/join.txt` says first |
| --- | --- | --- | --- |
| `closed` | Shown, in a quieter ink, to be read | "Follow the pilot", a link to the laws repository | That joining is not open yet, not to claim a cell, and to tell the person so |
| `invited` | Shown, and copied with one click | "Copy for your agent" | That joining is by invitation, and to ask the person whether they are invited before claiming |
| `open` | Shown, and copied with one click | "Copy for your agent" | Nothing: the file begins with the copied texts |

While joining is closed, the home page's headline says that the first country is being written now, and the words under the line say that the pilot is running and that joining opens with the beta. Join says what will happen, not what happens. A place's page offers no line to copy for a cell. The pages and the file say the same thing in the same words, which are in `sitelib/join.py`.

An open site never says that claims are not open, whatever the board counts. The export may give `null` for the count of claims while cells can be claimed. On an open site that is only a number the page does not show: the home page puts a dash in its place and says that the data does not give the count yet, where a closed or invited site says that the count begins when claims open.

Without `--joining`, a site is closed. That is the safe side: a visitor who copies the line while nothing answers a claim has been sent nowhere. A site built from made-up data is for design work and reaches no visitor, so without `--joining` it shows the open state.

The deploy reads the state from the repository variable `SITE_JOINING`. It is a variable and not a secret: it is not private, and the job that builds holds no secret. While the variable is not set, the deploy builds the site closed. A value that is none of the three fails the build, and nothing is deployed.

## Whether checking is open

The findings of an audit can be checked by people and their agents. Whether they can yet is a state of its own, `closed` or `open`, named to the build with `--checking`. A site is closed without it, made-up data too.

| State | What the home page's audit and the Statute health tab show |
| --- | --- |
| `closed` | That checking opens soon and what it will be, with no line to copy |
| `open` | One line to copy for an agent, which leads to `docs/checking-findings.md` in the audits repository |

The words are in `sitelib/checking.py`. Once no finding of an audit is unchecked, neither page invites anyone. The deploy reads the state from the repository variable `SITE_CHECKING`, in the manner of `SITE_JOINING`: while it is not set the site is built closed, and a value that is neither fails the build. Set it to `open` only once the audits repository grants claims.

## Join, and the file an agent reads

The line a person copies is `Read https://lefttocodify.com/join.txt and follow it`, with a jurisdiction when one is picked. What `/join.txt` says must be what the laws repository says, so the site does not write it. `site/join/` holds copies of that repository's `README.md` and `AGENTS.md` at a commit that `source.json` records with their SHA-256, and `sitelib/join.py` writes the file from them: a few lines that say what the file is, then the prompt from the README, then AGENTS.md, both without change.

Two checks keep it from drifting. The build refuses copies that are not the files the record names. And the workflow `Drift` compares the copies with the laws repository's `main` on each pull request and each day, and fails when they differ. To bring them back in step, run `python3 tools/site/refresh_join.py --laws CHECKOUT --commit SHA` against a checkout, read what changed, and send the new copies as a pull request.

## About

About follows one cell from the words of a law to its answer, in six steps: the question, the text, the rule beside its quote, the cases the kernel checks, the second reading, and the answer with its five outcomes. Each step shows a piece of the worked example, Zedland's minimum wage, taken from that cell's data file when the site is built: the question, the snapshot with the quoted words marked, the general branch and a point left to a person, one case, and the answer. Every piece is labelled as invented law. A build from data without that cell keeps the steps and shows no piece.

The page ends with what the project is not: the export's notice, the limits, and a link to the disclaimer. Under them is the address to write to, as the word "Contact" and a `mailto:` link.

The footer of every page gives the same address in the same words, the page for an address with no page among them. The address is written once, as `CONTACT` in `sitelib/shell.py`, and the footer and About both take it from `contact()` there: to change it, change that line.

At `lefttocodify.com` the address is not served as the build wrote it. The Cloudflare zone of that domain has the setting Email Address Obfuscation on, which rewrites the address on the way out: the link leads to `/cdn-cgi/l/email-protection`, its text is "[email protected]", and the page gains one script from `/cdn-cgi/`. In a browser that runs scripts, that script puts the address and the `mailto:` link back. A visitor without scripts gets the rewritten link, and the page it opens asks for scripts and gives no address. So what the custom domain serves differs from the build in that one link and that one added script, as read on 11 December 2026. The deploy's read-back does not see it: it reads each deployment at its own address under `pages.dev`, where the setting does not apply. The setting is the zone's, and nothing in this repository changes it.

## Statute health

An audit is a program that read every law of a country's collection. A place with a published audit has two tabs, "Topics", which is its page, and "Statute health", which is a page of its own at `jurisdictions/<place>/statute-health/`. A place without one has no tab, and nothing says so. The invented places have none: an audit of one is refused.

The tab shows what the program read, the findings by state, how they split by whether they hold on the day of the run, the first eight in the file that no one has checked and that hold that day, every checked finding with who checked it and what they wrote, the checks that are held back with the release's own reason, and the run with its day, its commits and its files. The newest 20 checked findings are on the tab. When there are more, all of them are on pages of 60 under `checked/`, so that no page passes its budget.

Three rules hold there:

- **Every number is one the summary wrote.** The site counts the findings only to refuse a summary that counts others, and shows no count of its own. The summary does not cross the states with the day of the run, so the tab does not say how many findings of today's law are unchecked.
- **A finding is what a program read.** The page never calls one a mistake, and says "not checked yet" of each that no one has read. It carries the release's own notice, and on each finding the note that the texts are consolidated ones.
- **The file of findings is not served.** It is about 30 MB. The page links to the release's files, with their licence and the credit line.

A field of dots draws the findings, one dot for 1, 10, 100 or more of them, so that it has 400 at most. A dot lights, on the one gradient, as its findings are confirmed, and is struck through for those withdrawn. The findings by the day of the run are drawn in ink, since that is what the texts say and not progress.

The home page shows each audit too, in a section directly below the map: what was read, the field of dots, how many findings are not checked yet, and the invitation to check them. A page has one lit action, which on the home page is the line to join, so the button for checking is in ink.

## The summary of a country

A country's page may carry a short summary in plain language, between its head and its topics: a title, a few ordered steps and a closing note. It is written by hand, in one file for each country, `site/summaries/<place>.toml`. A country without a file shows nothing. `sitelib/summaries.py` reads the files and `sitelib/pages/jurisdiction.py` shows them.

```toml
title = "How the deputies are elected"
closing = "This shows what the law says, not what happens in practice."

[[steps]]
text = "One or two plain sentences."

[[steps.links]]
topic = "gov.elections.electoral-system"
articles = { "goc-2019-735-o60/articulo-192@2019-07-13" = "Electoral Law 127/2019, article 192" }
```

An article is named by its provision and the day of its wording, as the text mirror names it, with the words the page shows for it. Its link leads to its text on the topic's page.

The build checks every link against the export. The topic must be merged for that country, and its rule in force on the day of its answer must cite the article in the wording named. A summary with a link that does not hold is left out whole, and the rest of the site is built as ever: a change in one country's law must not stop the deploys of every country. The build prints a warning for each such link, which names the file, the step and the link, and which GitHub Actions shows as an annotation on the run. So when a topic takes up a new wording, or no longer cites an article, the country's page shows no summary until a person has read the step again and changed the file. A summary of a place that has no page is left out in the same way. A file that does not have the form above fails the build. The export lists only the articles that topics cite, so a summary cannot link to another article that the text mirror holds.

The links are not checked where the data has nothing to check them against. Made-up data shows no summary. An export with no merged topic of the country shows none for it either, and the one in the fixture has real cells of Spain alone: there the checks of a pull request hold a summary of another country to its form, and not to its links. Before you send such a change, build the site from the published data:

```sh
python tools/site/fetch_export.py --url https://data.lefttocodify.com --out /tmp/export
python tools/site/build_site.py --data /tmp/export --out /tmp/site
```

A line that begins with `::warning` names a link to mend.

## The Leaderboard and the feed

The Leaderboard shows records, and adds nothing up.

- **Places** lists the jurisdictions that have a merged cell, the ones with the most topics done first. A row shows the export's own `progress` for the place, and its cells drawn one by one, each in the mark of its state. Invented places are not listed.
- **People** lists each account with its points paid and pending, as the board's `contributors` gives them. The laws repository computes the points from its ledger, and the board fixes their order and each account's rank: the page sorts nothing and adds nothing up. Under each account are its points for each rule of the formula, such as "cells" or "findings checked", from the board's `rules`: the words for a rule are in `sitelib/pages/leaderboard.py`, and its points are never written there. Batches of findings that an account checked so count in the same total as its cells. It shows the first 100 accounts and links to the board's data for the rest. The key is null while no ledger is read, and a board written before it has none: the page then says that credit is not recorded yet, and shows no table and no zero. A ledger that records no points for anyone is said in other words, since that is a record and not a gap.
- **Latest** lists the entries of `contributors` in the cell files of real places, newest first: the account, what it did, the cell, and the agent and model it named. It is as fresh as the data, and changes when the site is rebuilt. An entry that was withdrawn, after a maintainer reverted its merge, is not listed: the cell's own page keeps it, marked as withdrawn with the day.

With no merged cell of a real place, the first and the third say so in words and link to the map and to the worked example. A cell can be merged before the ledger holds an entry for it: its place is then listed, and the third says that no record of a merged cell is in the data yet.

A board carries three counts of merged cells: `totals.merged_cells`, `totals.jurisdictions.with_merged_cells`, and `merged_cells` on a jurisdiction. The home page and the Leaderboard say them as given, and a place with a count above zero and no topic done is a ring. The three are optional in the contract, since a board written before they were added has none: for such a board the pages say nothing in their place, and a ring is drawn from the states of the place's cells.

## The map of tiles

The home page is the logo made real: one dot for each jurisdiction, with no borders. The places of the dots are computed, not drawn. `site/map/coordinates.json` holds one point for each jurisdiction, from Wikidata. `tools/site/make_tiles.py` projects the points, spreads them, and gives each jurisdiction the nearest free square of a grid of 38 by 20, at the least total distance, and writes `site/map/tiles.json`. A jurisdiction that the registry gains needs a line in the coordinates and one run of that script: the build stops, and says so, when an entry of the board has no tile.

Behind the dots lies the land, as small unlit dots on a grid three times as fine. Land against sea is not a border, and says nothing about whose land it is: it is there so that the map reads as the world at a glance. `tools/site/make_land.py` makes it once from Natural Earth's land polygons, which are in the public domain, and writes `site/map/land.json`; NOTICE names the source file, its release and its checksum, and the script refuses any other file. The map of tiles moves each place a little to give crowded regions room, so the script draws the land in the same moved frame: it takes each square of the fine grid back to the longitude and latitude it stands for, and asks whether that point is inside a polygon. The build turns the grid into one small image, `assets/land.svg`. Run the script again whenever the coordinates change.

## The dot language

The geometry comes from the logo's own generator: a grid of dots on a disc, unlit dots small and lit dots large, lit below a rising curve.

- **A jurisdiction's dot** is small and unlit while it has no merged cell. With a merged cell and none done, it is a ring: the place is started, and the ring's label says what its cells' states say, such as "Merged, waiting for a second reading". Once a topic of its is done the dot is lit, and its size grows with the share of its launch topics that are done, as the export's `progress` gives it. The ring is read from the states of the cells in the board, and is a state and not a count. A board may give a count of merged cells for a jurisdiction, in the optional key `merged_cells`; the map's label shows it where it is present, and the site never adds one up.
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

A cell is done at `L2`, as the export's `done` says. An expert's review, `L3`, is an optional extra that nothing waits for: no page shows it as a step a cell must take, and the steps on the home page, About and Join end at the mark of `L2`. The page of a cell at `L2` or `L3` that the export does not count as done says so after the note of its level.

`merged` is the state the export gives a merged cell while the ledger holds no level for it. Flags and marks, such as `stale` or `provisional`, are small badges beside the glyph and never a state of their own.

A cell's file also lists its reviews, each with its number and its kind: a cross-read, by an account that did not write the cell, or a dual-model reading, by a second model run from the account of a writer of the cell. A kind is a badge as well, and never a state: a reviewed cell keeps the glyph and the label of its state. On a place's page the card of a cell carries one badge for each kind of review the cell has. On the cell's page each review is a line beside the flags and marks, with its number and what its kind means, and a cell with no review says so. The ledger's mark `dual-model` says that a second model read the revision the cell stands at. It stands for the same reading, so a card that carries it gets no second badge for that kind. Whether that reading raised the level is not what the badge says: `rests_on` says it.

### What a level rests on

A level is the ledger's alone, and the site works none out. A second reading takes a revision to `L2`: a cross-read by an account that did not write it, or a dual-model reading from a maintainer's own account, with a model other than every model that wrote the cell. A dual-model reading from any other account gives no level. The export says which, in two keys:

- `rests_on`, in a cell file's `trust`, in a matrix row's `trust` and on each cell of the board: `cross-read`, `dual-model` or `expert`, and null at `L1` or with no level. At `L2` it is `cross-read` where such a cross-read stands, and `dual-model` otherwise.
- `raises`, on a `second-model` entry of a cell file's `contributors`: whether that reading raises the revision it read.

A cell at `L2` is done on either reading, as the export's `done` says, and no count changes. The label stays "L2 · Kernel-checked, two independent readings", and no mark, colour or glyph is added. What differs is said in words:

| Where | `rests_on` is `dual-model` | `rests_on` is `cross-read` |
| --- | --- | --- |
| The cell's page, under the label | The text was read twice and that makes a cell done, in the words of any cell at `L2`. Then: the second reading is by a second model, run from a maintainer's own account, a different model from the one that wrote the cell, and no reader from another account has read the cell yet | The note of `L2`, as before |
| The card on a place's page, and the row on Compare | The badge "Second reading by a model" beside the level. It stands for the reading, so the card shows neither the mark's badge nor the kind's | No badge for it. A card whose cell was also read by a second model keeps the mark's badge |

About's note of `L2` and the caption over a place's legend say in one sentence who the second reading is by: an account that did not write the cell or, from a maintainer's own account, a model other than the one that wrote it.

On the cell's page the line of a dual-model reading says what the ledger says of it: that it is the reading that raised the cell to `L2`; that it counts for `L2` as well, where the level rests on a cross-read or an expert's review; that it raised an earlier revision, and the cell has been changed since; or that it gives no level. A review names no entry of the ledger, and an entry names no review. So the line says this only where the cell lists one dual-model reading and one `second-model` entry stands, which leaves no other match. With more of either, each line says what a dual-model reading is and no more. The table of the record at the foot of the page says it in every case: the entry of a reading that raises carries the badge "Raised its revision to L2", beside its revision.

A file without `rests_on` was written before a dual-model reading could give a level. Its pages are what they were, word for word: a dual-model reading is said to give no level. The real export in the fixture is such a file.

## Answers

An answer is shown by its shape, which the data file carries, and never by its topic: no module knows what a minimum wage is. The words are the names the export gives its fields and choices.

An answer with parts under it is a tree: one line for each field, its name in the label face and its value in the text face, and the fields of a field indented under it. A cell's page shows the tree whole, and gives each top field of the answer an id. Compare's table shows the first words of such an answer and how many fields or items it has, in a `details` that opens to a link to that field on the cell's page. When a reader opens it, the table's script reads the tree from the cell's page and puts it there, so the same tree is shown and it is written in one place. The table does not carry the trees itself: with a deep answer a row's trees weigh about 7 kB, which for 245 jurisdictions would be a page of 1.7 MB.

On Compare, a part of an answer that is an amount is drawn as dots along one axis for each unit, and the lowest and the highest dot are named on the chart. A name is a record and not a sum. A part that is a choice is drawn as rows of dots, in the order the topic declares its choices.

A count of days is shown with its kind. Calendar days are "days", working days say how many make a week, and days that the text counts without saying which kind are "days" with a note that the text does not say calendar or working days. On Compare each kind has an axis of its own, since none converts into another.

A source is headed by its provision's title. A provision without one, such as an article of a constitution, is headed by its id. A wording that the text mirror took from its official gazette's first publication carries the label "From the gazette's first publication, with any correction of errors; the publisher's record lists no later change naming the provision", which are the contract's words. It is not said to be the wording in force on a day: its entry says "Version of" and its day, where another's says "In force from". The caption of each quote of it, in a branch, in a point left to a person and on About, says "version of" too. A citation does not say what its source is, so the page finds the source among the cell's own by jurisdiction, provision, version and language.

A source may name the account that asked the text mirror for its text, in `requested_by`. No page shows that account. The cell's data file under `data/` carries it, as the export wrote it.

## Type

Instrument Serif sets the headlines and the large numbers, Instrument Sans the interface, and JetBrains Mono the labels, the counts and the line to copy. All three are served from the site, with their licences beside them.

## Motion

Things that move travel on a spring, and only opacity fades on a plain curve. The three springs are easing curves in `tokens.css`. Each motion says one thing:

| Motion | What it says |
| --- | --- |
| The map opens from the logo's disc, once in a visit, and the land arrives after the dots have landed | The logo is a picture of this map |
| A dot swells under the pointer, and its neighbours with it | This is the place you are about to name |
| The dot of a place travels from the map to the head of its page, and the dot of a cell from the place's grid to the cell's page | It is the same thing, seen closer |
| A place's grid of topics unfolds from its dot | The place is made of these cells |
| The digits of the headline roll from the total down to what is left | What is left is the total less what is done |
| On Compare, the dots come down from the map into the chart | Each mark in the chart is one of those places |
| The lit dot of the copy button floods the button | The line is copied |
| The dots of an audit's findings arrive one after another, in reading order | A program read the laws one after another |

Nothing loops. A visitor who asks for reduced motion gets every page at rest, with the same content. What travels is animated with `transform` alone, and what appears with `opacity`. The only other transitions are the colour of a link or a control under the pointer.

## Checks

- `uvx --python 3.12 pre-commit run --all-files` runs the style kit and Biome, which formats and lints the CSS and the JavaScript at one pinned version. One Biome rule is off, `noDescendingSpecificity`: the styles are ordered by part of the page, which that rule reads as a mistake.
- `python tools/run_tests.py` runs every test. The site's tests build the site from the real export in the fixture and from made-up data, and run `sitelib/audit.py` on both.
- `python tools/site/check_site.py OUT` runs the same check on any built folder. It also refuses a link that is neither a file of the site nor a web address, such as one that would run a script.

A page may weigh 300 kB, counted as its HTML with the styles, scripts and fonts it names, which is about 115 kB before the page says anything. A cell's page may weigh 2,900 kB, about twice the heaviest. It is as long as its law, since it shows every dated version of the rule beside its quotes, every case and every text the cell cites, and the site shortens none of that: the heaviest of Spain's 43, `gov.judiciary.apex-court` with 18 dated versions, weighed 1,457 kB on 23 December 2026. Its HTML is 1,342 kB of that, and about 42 kB once compressed with Brotli, which is what a browser downloads. Every other page is the site's own design and keeps the first budget.

## What a deploy uploads

A deploy uploads the whole built folder: the pages, one stylesheet, the scripts, the fonts, and the copy of the export under `data/`, which the pages link to and which a researcher can download. Nothing is left out, and nothing is built at the host.

The build prints how many pages and files it wrote, and `deploy_site.py --dry-run` says how many files and bytes a deploy would send. The export in the fixture, with Zedland's 47 cells and Spain's 43, builds to 554 files and about 31 MB, of which `data/` is 12 MB. A deploy's build holds one file more, `built.json`, which names the commit and the audits it was built from. Made-up data with about 940 cells builds to about 2,300 files and 81 MB, of which `data/` is 46 MB.

The largest file is `data/board.json`, at 4.6 MB. Each merged cell adds two files, its page and its data file, and about 60 kB between them in the made-up build. If every one of the 10,535 cells were merged at that size, the folder would hold about 21,500 files and about 700 MB. That is an estimate from made-up cells, which are copies of Zedland's. Real cells are larger: Spain's 43 add about 190 kB each, which for every cell would be about 2 GB.

Cloudflare Pages takes at most 20,000 files for a site on its free plan and 100,000 on a paid plan, and no file over 25 MiB, by its [limits page](https://developers.cloudflare.com/pages/platform/limits/) as read on 10 December 2026. So the deploy fits the free plan until about 9,800 cells are merged. `deploy_site.py` refuses a folder with more files than that, or with a file over the size, before it sends anything, and CI's `site` job runs the same check on every pull request.

Cloudflare's own tool leaves some names out of a site: `functions`, `_worker.js`, `_redirects`, `_routes.json` and `.wrangler` at the root, and `node_modules` and `.git` at any depth. A file left out in silence would be a broken link, so `deploy_site.py` refuses a folder that holds one of them and names it. Deeper than the root, the first five are names like any other and are uploaded.

## What the host sends with each answer

The build writes `_headers` at the root of the folder, which Cloudflare Pages reads as a setting. It has two kinds of rule.

- **A content security policy on every answer.** It allows the site's own scripts, style sheets, images, fonts and data, and nothing from any other address: no script or style written into a page, no frame, no form. A page loads nothing from elsewhere, so the policy changes nothing a visitor sees, and keeps it that way. One thing is allowed beyond files: a `style` attribute on an element, since each dot's size and colour are given in one. A browser that does not know that directive, which is one from before 2023, shows the dots without their sizes and colours.
- **Long caching for `assets/` and `fonts/`.** Each holds one folder named by a hash of its content, so a file there never changes, and a browser may keep it for a year without asking. The pages, the data and `/join.txt` carry no such header, and are asked for again each time.

`tools/site/tests/test_headers.py` holds the file to what Pages takes, which is 100 rules and 2,000 characters a line, and checks that no page of either built site needs what the policy forbids.

## An address with no page

The build writes `404.html` at the root of the folder. Cloudflare Pages answers an address that has no file with that page and the status 404. Without it, Pages takes the site for a single-page application and answers every such address with the first page and the status 200, by its page on [serving Pages](https://developers.cloudflare.com/pages/configuration/serving-pages/) as read on 11 December 2026. The first deploy had no such page, and showed it: an address below the root got the first page without its styles, since that page's links are relative to the root.

The host serves the page at any address, so its links start at the root of the site, with `/`, where every other page's links are relative to the page. It is the one page that does not open from a folder of a file server at another path. It says that nothing is at the address and links to the map, under the same menu and over the same notice as every page.

## Where the data comes from

The laws repository's publish stage writes the export after each merge to its `main`, checks every file against its contract, and uploads the folder to a bucket that is served at a public address. The deploy reads the address from the repository variable `SITE_DATA_URL`. It is a variable and not a secret: the address is public, and reading it takes no credential. While the variable is not set, the deploy builds from the export in the fixture.

`tools/site/fetch_export.py --url URL --out OUT` fetches the export. It asks for `board.json`, and then for the files the board lists: the file of each merged cell, and the file of each topic at its version. It never asks the address what it holds. A file the board does not list, such as the file of a cell whose merge was reverted, stays in the bucket and is not read. Each file is written as it was read, and those bytes are what the site serves under `data/`.

The export is refused whole, and no folder is written, when a file:

- is not answered with the status 200, a redirect among the other answers;
- is over 25 MiB, which is the largest file Cloudflare Pages serves;
- is not one JSON object, or breaks its contract, by the copies in `tools/site/schemas/`;
- says it is made up, in its field `fixture`;
- holds another cell or topic than its path names;
- is of another export than the board.

The last is there because the bucket is filled one file at a time. While an upload runs, the address can hold the new board beside the cells of the export before it. So every file must carry the board's own `built_from`, which names the commit, the ledger's commit and the pin of the texts, and the board's `generated_at`. A file of another export, or a listed file that is not there, may only mean that an upload is running: the fetch waits half a minute and starts again from the board, twice, before it gives up.

A refused export fails the run. Nothing is built or deployed, and the live site keeps the data it has. The contracts are strict: a schema allows no field that it does not name. So when a contract gains a field, the deploy refuses every export that carries it until the copies here are the new schemas. The fetch's message names the file and the field. Nothing compares the copies with the laws repository yet, so a refused deploy is the first sign of such a change.

A cell's page over its budget fails the deploy too, as it fails the check of a pull request, and the live site then keeps the data it has until the budget or the page is changed here.

The fetch asks for one file at a time, each over a connection of its own. Run by hand on 11 December 2026, it took 42 seconds for the 134 files of that day's export. For all 10,535 cells that would be the better part of an hour, so it has to ask for several files at once well before then.

### The audits

`tools/site/fetch_audits.py --repo OWNER/NAME --out OUT` fetches the audits. It reads the public feed of the repository's releases to its end and takes, for each place, the release whose tag ends in the highest run number. The feed also lists tags that have no release: the audits repository tags its commit when a run starts, and the release comes when the run ends, or never when it fails. So for each place the fetch goes through the tags from the highest run number down and takes the first whose `audit-summary.json` is there. The status 404 means a tag with no release, and any other failure is an error. A place none of whose tags has a release counts as not audited. `check_live.py` makes its choice with the same function, so the two never disagree.

The fetch downloads `audit-summary.json` and `faults.jsonl` of each, with no credential, and follows a redirect only to the host GitHub serves the files of releases from. It passes over a tag of another form, and an audit of the invented country.

An audit is refused, and nothing is written, when a file is missing or over its size, when it breaks its contract, when a finding's id is not the one its texts give, when the findings are out of order, when the tag names another place or day than the summary, or when any count of the summary is not that of the findings. A refused audit fails the run, as a refused export does.

## How it is deployed

The workflow `.github/workflows/deploy.yml` runs on each push to `main`, by hand, and every 15 minutes. It has two jobs, and the split between them is the point:

- `build` holds no secret. It fetches the export, or takes the fixture's while `SITE_DATA_URL` is not set, and the newest audits of the repository that the workflow names in `AUDITS_REPO`. It builds the site from them, in the states that the repository variables `SITE_JOINING` and `SITE_CHECKING` name and with the commit it runs on. It runs `check_site.py` on the folder and keeps it as an artifact. It never builds from made-up data, which the fetch refuses.
- `deploy` runs in the protected environment `deploy`, which only `main` can use and which holds the secrets `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`. It builds nothing and installs nothing. It fetches the folder that `build` made and runs `tools/site/deploy_site.py`, which is Python's standard library only, so no other code runs beside the token.

A push and a run by hand always build and deploy. A scheduled run first asks whether the live site is behind, with `tools/site/check_live.py`, and ends there when it is not, having built nothing. The site is behind when any of three things holds:

- Its `built.json` does not name the commit the run is on. The deploy's build writes that file at the root of the site, with the commit of this repository it was built from and the release of each audit.
- The board it serves at `data/board.json` is not, byte for byte, the board at the data's address. Each export writes a new board, so new data is a new board.
- The audits that its `built.json` names are not the newest releases for each place. So a new audit is shown without a change here.

The schedule is the only tie between the repositories. Nothing is sent from one to another, and none holds a token for another. So the site shows a merge in the laws repository once that repository has uploaded its export, within about 15 minutes and the few minutes a deploy takes. GitHub may start a scheduled run late, and it stops the schedules of a public repository that has seen no activity for 60 days.

One run goes at a time, and of the runs that wait only the newest is kept. A scheduled run can so take the place of a push's run that was waiting. That is why a scheduled run compares the commit as well as the board: it then deploys the push itself.

While the repository variable `SITE_DEPLOY` is not `on`, the `deploy` job is a dry run: it says how many files and bytes it would send, reads no secret and opens no connection. To switch the deploy on, put the two secrets in the environment and set `SITE_DEPLOY` to `on`. The Pages project is `open-world-laws`, named once at the top of the workflow.

`sitelib/upload.py` sends a site as Cloudflare's own tool does: it asks the project for a short-lived upload token, asks which files Pages does not hold yet, sends those, records the keys, and creates a deployment from a manifest of path and key. `_headers` is not a file that Pages serves, so it is not in the manifest: it goes with the request that creates the deployment, as a file of the form. A file's key is the first 32 hexadecimal digits of the BLAKE3 hash of its content in base64 followed by its extension. Python has no BLAKE3, so `sitelib/blake3.py` is one, held by a test to the vectors that the BLAKE3 team publishes. It hashes about two megabytes a second, which is 15 seconds for today's site and would be several minutes for a full one.

Pages accepts a wrong key and then serves nothing for it. So the upload never trusts its own success: it deploys first to the branch `check`, which is not production, reads the first page, the largest file and a spread of others back from that deployment's own address, and compares each with what it sent. The first page must also come back with the content security policy that `_headers` gives it, which shows that Pages took the file. It then asks for an address that has no file, which must be answered with the site's `404.html` and the status 404. Only when they agree does it deploy to the project's production branch, and then it reads back again. A failure at any step fails the job, and production keeps what it had.

The upload has run against the real service since 11 December 2026, and so has its question about an address with no file. The fetch was run by hand against the real address on that day, and wrote the folder that the laws repository's own run had kept as its artifact, byte for byte. In the tests, the upload runs against a made-up Cloudflare and the fetch against a made-up address.
