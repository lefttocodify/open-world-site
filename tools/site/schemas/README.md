# The contracts of the data the site reads

`board.schema.json`, `cell.schema.json` and `matrix.schema.json` are copies of the files of the same names in `tools/schemas/` of [lefttocodify/open-world-laws](https://github.com/lefttocodify/open-world-laws), at its commit `eedf0720d81526dadd1c9354d5ae32871a110ce6`. That repository's `tools/schemas/README.md` explains every field.

One entry of `cell.schema.json` is ahead of that commit: a source's `title` may be null, since an article of a constitution has no heading. The laws repository is making the same change to `cell/1`. When it is on that repository's `main`, copy its file here in place of this one and take this paragraph out.

The tests check the fixture and the made-up export against these copies. When a contract changes, copy the new files here, name the new commit above, and replace the fixture: the tests then show what the site must change.

`tools/site/sitelib/jsonschema.py`, the validator the tests use, is a copy of `tools/owllib/jsonschema.py` at the same commit.
