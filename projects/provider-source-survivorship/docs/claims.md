# Claims

Paths are inside this project. "Run copy" is a copy of the project installed with `pip install -e ".[dev]"` on Python 3.13.

- "A winner is chosen for each field, not for each record." | src/provider_survivorship/data.py:16 | live: phone and license status showed different sources for one doctor
- "The limit: providers are matched by their identifier number alone." | src/provider_survivorship/sql/candidates.sql:5 | read both SQL files: rows are grouped by npi and field
- "A value past its age limit loses to a fresh one from a lower source." | src/provider_survivorship/sql/candidates.sql:17 | live: Quill's self-attestation (190 days, limit 120) lost to the roster
- "The limit: when each source's value is too old, the top ranked one still wins." | src/provider_survivorship/engine.py:101 | read the ordering (stale, then rank, then date) and the reason text for that case
- "The schema check gives a line number with each finding." | src/provider_survivorship/standards.py:57 | live: pressed Check schema, 8 findings with line numbers
- "The limit: an ALTER TABLE on its own comes back with no findings. A comment that names a column can move the number to the comment." | src/provider_survivorship/standards.py:12 | live: an ALTER TABLE adding a FLOAT column gave "No findings"
- "In the Golden record table, click Dr. Avery Quill's phone. Lineage and history shows three values, and says the old self-attestation lost because it is past its age limit." | src/provider_survivorship/data.py:77 | live: three rows
- "A comment that names a column can move the number to the comment." | src/provider_survivorship/standards.py:71 | run copy: a comment above the column moved the finding to the comment line

## Not run

- Docker build: no Docker here.
- `azure-pipelines.yml` and the DDL against a database: not run.

## Pictures

Pending: a script adds main.webp and after.webp.

## Unsure

Nothing.
