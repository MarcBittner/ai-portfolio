# Claims checked

- "It inserts 44, 45 and 30 cases, and one unreadable case goes to quarantine." | src/platform_core/migration.py:150 | live page: reset, then three batches
- "Ten decisions reach the old system and one is held as a conflict." | src/platform_core/migration.py:237 | live page, steps as written
- "You see 201, then 200 for the retry, then 409 for a changed body." | src/partner_api/app.py:110 | live page, the double filing button
- "A newer edit in the old system is not overwritten by write-back." | src/platform_core/migration.py:237 | live page: held_as_conflict listed the edited case
- "A stopped backfill resumes where it was." | src/platform_core/migration.py:149 | live page batches showed remaining rows falling; tests/test_migration.py
- "A retried filing creates one application." | src/partner_api/app.py:110 | live page retry returned the same reference
- "A partner cannot decide from an old copy." | src/partner_api/app.py:152 | live page, second decision with the old tag gave 412
- "Shows the query plan with and without a partial index over 60,000 rows" | src/platform_core/migration.py:30 | live page query plan
- "a stay over 180 days outside category F1, or an applicant under 18, is referred." | src/platform_core/migration.py:196 | read evaluate()

## Not run
- None of the Try it steps. The container command is not printed; tests and the gunicorn line ran against a local Postgres 16.

## Pictures
- pending

## Unsure
- None.
