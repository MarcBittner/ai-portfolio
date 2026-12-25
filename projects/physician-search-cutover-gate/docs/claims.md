# Claims

- "Matching the old page is not enough." | src/cutover/gate.py:75 | live page: draft1 has no differences and is Blocked
- "The gate looks for a parameter pasted into executed SQL." | src/cutover/gate.py:29 | live page: draft3 Blocked on @sort
- "The limit: it is a text pattern, so comments or other ways of joining text can hide one." | src/cutover/gate.py:31 | Python: a CONCAT version and a block comment both returned no parameter
- "A sign-off cannot release a blocked draft." | src/cutover/gate.py:97 | Python: draft1 with signed_off stays Blocked
- "A test compares the written rules with the checks." | tests/test_gate.py:55 | `pytest -q`: 9 passed, 5 skipped

## Not run

- SQL Server tests: no SQL Server here.
- Docker image: not built.

## Pictures

- pending

## Unsure

- none
