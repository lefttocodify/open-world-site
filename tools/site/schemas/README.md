# The contracts of the data the site reads

`board.schema.json`, `cell.schema.json` and `matrix.schema.json` are copies of the files of the same names in `tools/schemas/` of [lefttocodify/open-world-laws](https://github.com/lefttocodify/open-world-laws), at its commit `3a5a457c48303195e6abccfd54a471d94df349c6`. That repository's `tools/schemas/README.md` explains every field.

The tests check the fixture and the made-up export against these copies, and a deploy holds every file it fetches to them. When a contract changes, copy the new files here, name the new commit above, and replace the fixture: the tests then show what the site must change.

`tools/site/sitelib/jsonschema.py`, the validator the tests and the fetch use, is a copy of `tools/owllib/jsonschema.py` at the same commit.
