# Claims

- "KQL is translated, not passed through." | src/huntdesk/kql.py:84 | Ran the preloaded query: "Ran as" showed SQL with a placeholder.
- "Only `where`, `project`, `summarize count() by`, `sort by` or `order by`, and `take` or `limit` are read, and some malformed queries cause a server error." | src/huntdesk/kql.py:116 | "Account in (" raised IndexError; "or" was refused. `order by` and `limit` are aliases.
- "The SQL box screens what you type." | src/huntdesk/engine.py:29 | DROP TABLE refused; a reader found pragma_optimize still writes
- "Limit: it is not a strict read-only guard, since some SQLite functions can write. The budget counts steps, not seconds. The word check also refuses a harmless query with "update" inside a quoted string." | src/huntdesk/engine.py:9 | SELECT 'update' was refused.
- "It refuses comments and a list of write words, and returns at most 200 rows." | src/huntdesk/engine.py:8 | DROP TABLE refused; ROW_CAP is 200
- "A query run on its own is stopped when it passes a step budget." | src/huntdesk/engine.py:17 | test_runaway_query_is_stopped
- "Limit: it is not a strict read-only guard, since some SQLite functions can write." | src/huntdesk/engine.py:9 | a reader ran SELECT * FROM pragma_optimize(65538): a table was created
- "The skill gap is computed, not typed in." | src/huntdesk/engine.py:107 | Opened Team coverage: s3 GCIA has no holder.
- "Evidence files have hashes to compare." | src/huntdesk/engine.py:132 | test_verify_detects_tampering.
- "The page has no button for that, and the same four files are listed for each accepted host name." | src/huntdesk/engine.py:117 | Built a plan for another name: same manifest.
- "The app sends nothing to any host." | src/huntdesk/engine.py:114 | Read collection_plan: it returns strings only.
- "A table name typed in lowercase still reads the other tables." | src/huntdesk/engine.py:48 | osquery mode "select * from threatintel" returned 3 rows.

## Not run

- All Try it steps on the live address: this network refuses the host. Run on a local server with a headless browser.

## Pictures

Pending. A script adds them.

## Unsure

None.
