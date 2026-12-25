# Claims

- "The model cannot add a finding." | src/snowdesk/engine.py:35 | pytest -q, 28 passed, includes rejection of invented codes
- "Code writes the note when the small fallback model answers, or the note matches a pattern for claiming the work is done." | src/snowdesk/engine.py:68 | live app, fallback model answered: note written by code
- "One day lacks 85 rows, and the repair is a merge for that day." | src/snowdesk/domain.py:249 | live app: source 1187, target 1102, MERGE for 2026-12-15
- "Five changes give five findings." | src/snowdesk/domain.py:155 | live app, junior's risky change
- "eight labelled specs, written together with the rules, so this checks the rules against their own examples." | src/snowdesk/engine.py:88 | live app, Run eval 8 of 8

## Not run

The Try it steps ran on the live address and the tests locally. A local model gateway was not run.

## Pictures

Pending.

## Unsure

None.
