# Claims

Run on a local copy, Python 3.11. pytest: 12 passed.

- "A bad feed holds only what is built from it." | src/outcomes/pipeline.py:113 | pytest, test_late_attendance_holds_only_attendance, test_renamed_column_holds_only_college, test_duplicate_rows_hold_every_dashboard; the same three in the app
- "Limit: it catches late files, missing columns, failed tests and row counts more than 5% off." | src/outcomes/pipeline.py:56 | read in the code
- "An unclear match goes to a person." | dbt/models/marts/int_clearinghouse_match.sql:16 | pytest, test_ambiguous_match_goes_to_review; a clean run gives 860 matched, 12 needs review, 3 no match
- "The role decides what comes back." | src/outcomes/access.py:49 | list asked for as each role: refused for AI assistant and for an unknown role, 4 columns for Instructor, 5 for Program lead
- "Small groups are hidden." | src/outcomes/access.py:35 | pytest, test_small_groups_are_hidden; totals by university and course: 1 of 20 groups hidden
- "A completed count of 1 or 2, or within 2 of the whole group, is blanked too." | src/outcomes/access.py:38 | read in the code; by university, course and term 6 of 40 groups have figures hidden
- "Taking the shown groups from the course total gives back the one hidden group." | src/outcomes/access.py:10 | done: 126 in the course, minus 32, 29, 39 and 17, is 9, the true size of the hidden group
- "In the table, that source is six days old and has 8,400 rows where about 9,600 were expected." | src/outcomes/pipeline.py:57 | the health table of that run: "late: 6 days old; row count 8,400, expected about 9,600"
- "Now college enrollment is held, and the list of tests shows one step that failed and two that were skipped." | src/outcomes/pipeline.py:88 | the checks table of that run
- "Data: 1,200 students from a seeded generator, in four extracts." | src/outcomes/sources.py:37 | the health table of a clean run: 1200 enrollment rows, one per student
- "When enrollment is held: the data access screen refuses requests until enrollment passes its checks." | src/outcomes/app.py:86 | app with the doubled rows incident: refused
- "Run the tests first: they also compile the SQL models the app reads." | tests/conftest.py:13 | `dbt/target` deleted, pytest run, the manifest was back and the app started

## Not run

- The live address: this network refuses it. The Try it steps were done in a browser on a local copy.
- The container: no Docker daemon here.

## Pictures

- Pending: `docs/main.webp` (first screen) and `docs/after.webp` (step 4).

## Unsure

- Nothing left.
