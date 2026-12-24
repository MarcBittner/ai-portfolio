# Claims in the README and what was run

The app was run locally from this folder with uvicorn and driven with Chromium. The PL/SQL was
installed and run in a local Oracle Database Free 23 container.

- "Each visitor gets a fresh copy of the data." | src/rar/api.py:51 | test_sessions_are_isolated_and_page_serves
- "5 rows are loaded and 4 rejected, each with its reason." | src/rar/local.py:66 | page: loaded 5, rejected 4, with four different reasons
- "Under 2. Report, two parts are late, one of them by 82 days." | src/rar/local.py:104 | SN-1004 is 82 days over, SN-1001 is 59
- "Each one is refused with its own code." | src/rar/local.py:87 | ILLEGAL_MOVE, OUT_OF_ORDER, UNKNOWN_SERIAL, BAD_DATE
- "It is applied, and the audit trail under 4. Assets and audit trail lists only the two changes that went through." | src/rar/local.py:14 | two rows after steps 2 to 4
- "Press **Trigger: extension** under **5. The PL/SQL** to read the Oracle version of the rule that refused the skipped step." | src/rar/api.py:13 | Skips a step gave ILLEGAL_MOVE from the SQLite trigger in src/rar/local.py:10; the button shows db/03_extension.sql, which does not run on the page
- "Parts out for longer than the vendor's contract allows, most days late first" | src/rar/local.py:107 | page: 82 days over, then 59; a part added in a script with 11 days over, shipped later, came last
- "The status rule sits in the database." | db/03_extension.sql:3 | on Oracle: a hand-written UPDATE of SN-1004 to RETURNED answered ORA-20001; an INSERT with status RETURNED was accepted, and after an edit of allowed_moves the same UPDATE passed, which is the limit
- "A rejected row keeps its reason." | db/04_package.sql:85 | 5 + 4 = 9 rows read on both databases; after Run conversion the audit trail was empty and the applied update was gone
- "A repeated message is applied once." | db/04_package.sql:28 | Same message again: DUPLICATE; the same number with another serial: DUPLICATE too
- "Two updates for one part wait for each other." | db/04_package.sql:37 | two Oracle sessions on SN-1001: the second waited 2 seconds until the first committed, then answered ILLEGAL_MOVE; one number for two parts in two open sessions: both APPLIED
- "The page runs a copy that is tested against Oracle." | tests/test_oracle.py:19 | ran test_plsql_matches_local_twin on Oracle Database Free 23: passed; ci.sh:5 starts the same image in CI
- "The page uses SQLite, so it runs without Oracle." | src/rar/local.py:41 | ran the app and pressed the buttons on a machine without Oracle
- "Limit: the match is proven for that scenario of ten messages, not for other input." | tests/scenario.py:1 | counted ten messages in the scenario
- "A message dated in the future is accepted." | src/rar/local.py:86 | sent an update dated 2099-01-01: APPLIED

pytest: 3 passed with Oracle, 2 passed and 1 skipped without it.

## Not run

- The live address and the badge addresses: this network refuses them. The Try it steps were done on a local run instead.

## Pictures

Pending. Suggested: main.webp is the top of the page on opening; after.webp is the vendor feed and the audit trail after step 4.

## Unsure

None.
