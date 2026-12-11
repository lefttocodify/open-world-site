# The contracts of the data the site reads

`board.schema.json`, `cell.schema.json` and `matrix.schema.json` are copies of the files of the same names in `tools/schemas/` of [lefttocodify/open-world-laws](https://github.com/lefttocodify/open-world-laws), at its commit `ee6b4be8408a86db3b4b8f7942860db4e59b6e5e`. That repository's `tools/schemas/README.md` explains every field.

The tests check the fixture and the made-up export against these copies. When a contract changes, copy the new files here, name the new commit above, and replace the fixture: the tests then show what the site must change.

`tools/site/sitelib/jsonschema.py`, the validator the tests use, is a copy of `tools/owllib/jsonschema.py` at the same commit.
