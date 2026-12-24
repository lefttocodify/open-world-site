# The contracts of the data the site reads

`board.schema.json`, `cell.schema.json` and `matrix.schema.json` are copies of the files of the same names in `tools/schemas/` of [lefttocodify/open-world-laws](https://github.com/lefttocodify/open-world-laws), at its commit `3a5a457c48303195e6abccfd54a471d94df349c6`. That repository's `tools/schemas/README.md` explains every field.

The tests check the fixture and the made-up export against these copies, and a deploy holds every file it fetches to them. When a contract changes, copy the new files here, name the new commit above, and replace the fixture: the tests then show what the site must change.

`tools/site/sitelib/jsonschema.py`, the validator the tests and the fetch use, is a copy of `tools/owllib/jsonschema.py` at the same commit.

## The audits

`audit-summary.schema.json` and `finding.schema.json` are copies of the files of the same names in `schemas/` of [lefttocodify/open-world-audits](https://github.com/lefttocodify/open-world-audits), at its commit `7c2226019f21d71ee25313cd67838f3e303ef3e2`. That repository's `schemas/README.md` explains every field. They fix the two files of an audit that the site reads, and the tests and the deploy hold those files to them in the same way.

They use two keywords that the validator above does not have, `prefixItems` and `not`. `tools/site/sitelib/tuples.py` adds them beside it, so that the copy stays a copy.
