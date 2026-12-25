# Claims checked for the README

- "Totals are not enough." | src/cutover/checks.py:28 | live: 1,253 rows missing before the fix, 0 after
- "The access check reads the view." | src/cutover/checks.py:61 | live: 4,000 phone numbers readable, 0 after the fix
- "The server checks before cutover." | src/cutover/app.py:37 | tests: cutover without fixes returns 409
- "Some settings live in one file." | src/cutover/warehouse.py:12 | code read of main.tf, warehouse.py and the sqlx files
- "the report estimate drops from 1,646 MB to 99 MB" | src/cutover/checks.py:78 | live walk
- "All three checks are blocked and **Cut over** is disabled." | src/cutover/static/index.html:1 | live page on open
- "4,000 invented voters and 120 days of contact attempts" | src/cutover/warehouse.py:14 | code read

## Not run
- Dockerfile build: not run (no image builds in this batch).
- Terraform and Dataform: never applied or run.

## Pictures
- Pending: added later by script.

## Numbers in Try it
- "Phone numbers read hidden, and the report estimate drops from 1,646 MB to 99 MB." | src/cutover/checks.py:75 | live walk step 4
