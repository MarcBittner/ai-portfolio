# Claims

- "The model adds findings and removes none." | src/custody_ledger/text.py:108 | read the merge: model items are appended to the offline concerns; tests passed with ./run.sh test
- "Its note findings are limited to alteration, paperwork or origin gap, and pressure to skip checks." | src/custody_ledger/text.py:81 | validate_model drops other types
- "A model finding must quote the note." | src/custody_ledger/text.py:80 | ran validate_model: "no scratches" as provenance_gap was kept
- "Accept is refused when the review finds an unverified account or a duplicate serial." | src/custody_ledger/api.py:235 | IN-103 refused live; two same-serial intakes reviewed first were both accepted (200, 200)
- "Other HOLD findings need a reason of 10 characters or more; a value warning needs none." | src/custody_ledger/api.py:239 | IN-105 refused live without a reason; a value-only finding gives "review", severity warn
- "The database refuses UPDATE and DELETE on ledger entries." | src/custody_ledger/ledger.py:24 | both refused with "ledger is append-only"; INSERT OR REPLACE ran and the chain check then failed
- "Each entry carries a hash that covers the previous one, so the chain check catches a simple edit." | src/custody_ledger/ledger.py:38 | tamper button live: broken at the edited entry; rows with the last three removed verified ok
- "Undo is refused while a later entry that is still in force concerns the same intake or item." | src/custody_ledger/ledger.py:132 | ./run.sh test, test_reverse_restores_and_blocks_dependents
- "The same signed body with a new idempotency key creates a second intake." | src/custody_ledger/api.py:364 | posted twice with two keys: IN-107 and IN-108
- "A successful gateway response that is not JSON makes the review fail." | src/custody_ledger/llm.py:48 | stubbed an HTML response: llm.chat raised JSONDecodeError
- "A table shows seven requests and how the server refused each." | src/custody_ledger/static/index.html:129 | live: 7 of 7 refused
- "Each page load gets its own workspace with 3 accounts, 8 stored items and 6 pending intakes." | src/custody_ledger/data.py:28 | counted the seed data
- "The server holds up to 40 workspaces in memory; a restart clears them." | src/custody_ledger/api.py:18 | read the code; restart not run against the live app
- "240 generated records, offline rules only." | src/custody_ledger/evaluate.py:111 | ./run.sh eval: 240 cases, PASSED

## Not run

- Live steps were run with the model box unticked; the model path was not called live.
- ./run.sh commands were run on a copy of the project with Python 3.13.

## Pictures

Pending.

## Unsure

Nothing.
