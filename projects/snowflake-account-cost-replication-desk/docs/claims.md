# Claims

- "The model cannot add a finding." | src/snowdesk/engine.py:23 | pytest -q, plan validation test: an invented code is rejected
- "A code in its plan that the rules did not report is rejected and listed." | src/snowdesk/engine.py:23 | pytest -q, 26 passed
- "When a day's row counts match, its two hashes are compared too." | src/snowdesk/domain.py:142 | local app, replication replay: checksum day gets a merge
- "The target lacks 85 rows on one day, and the repair is a merge for that day." | src/snowdesk/domain.py:249 | local app: source 1187, target 1102, MERGE for 2026-12-15
- "Five changes give five findings." | src/snowdesk/domain.py:152 | local app, junior's risky change
- "precision and recall for each finding class on eight labelled specs." | src/snowdesk/engine.py:76 | local app, Run eval: 8 of 8
- "more than two account administrators, auto-suspend off or above 120 seconds, and sizes xl to 4xl under 30% use, given in whole numbers." | src/snowdesk/domain.py:103 | pytest -q

## Not run

No live demo exists. The model path was not run. Try it steps and tests ran locally.

## Pictures

Pending.

## Unsure

None.
