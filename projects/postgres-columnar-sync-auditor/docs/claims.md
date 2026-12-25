# Claims

- "The verdict comes from code." | src/colsync/diagnose.py:58 | live page: toast run verdict toast_nulled; read verdict()
- "The model's diagnosis is accepted only when it agrees." | src/colsync/diagnose.py:96 | live page: verified; read diagnose() branches
- "A drafted review is checked for numbers." | src/colsync/diagnose.py:120 | check_review on 3 drafts: sloppy/failed and spelled numbers pass, forgot caught
- "Model SQL is limited before it runs." | src/colsync/ask.py:36 | guard on 12 statements: DELETE, WITH, UNION, read_parquet refused; triple self join allowed
- "Up to 50 rows are compared." | src/colsync/api.py:144 | read fetchmany(50)

## Not run
- None.

## Pictures
- Pending: a later script takes docs/main.webp and docs/after.webp from the live address.

## Unsure
- None.
