# The contracts of the data the site reads

`board.schema.json`, `cell.schema.json` and `matrix.schema.json` are copies of the files of the same names in `tools/schemas/` of [lefttocodify/open-world-laws](https://github.com/lefttocodify/open-world-laws), at its commit `3bf935d8aac4dd0ad05d0823ac2a5f8de1d142d5`. That repository's `tools/schemas/README.md` explains every field.

One change is here before it is there. The `rule` list of `board.schema.json` also holds `finding_check` and `misreading`, the two rules that will pay an account for checking findings of the audits. The contract refuses a rule it does not list, so a deploy would refuse the first board that names one of them. Once that repository's `main` lists both, copy its file again, name its commit and take this paragraph out.

The tests check the fixture and the made-up export against these copies, and a deploy holds every file it fetches to them. When a contract changes, copy the new files here, name the new commit above, and replace the fixture: the tests then show what the site must change.

`tools/site/sitelib/jsonschema.py`, the validator the tests and the fetch use, is a copy of `tools/owllib/jsonschema.py` at the same commit.
