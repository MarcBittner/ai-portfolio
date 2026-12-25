# Claims

Local runs: `pip install -e '.[dev]'`, `pytest` (32 passed), `gunicorn` with `DJANGO_SETTINGS_MODULE` set. Live: headless Chromium, 2026-12-24.

- "A repeat sync skips migrated rows that have not changed." | src/travel_adjudication/service.py:76 | live Run sync again: 34 unchanged
- "Each application keeps a SHA-256 of its source fields." | src/travel_adjudication/service.py:33 | read checksum()
- "The match is on the old system's id." | src/travel_adjudication/service.py:76 | read sync()
- "A row that fails to parse is set aside." | src/travel_adjudication/service.py:89 | live: L0006 and L0012 quarantined with reasons
- "A name or date the code cannot read goes to quarantine with the reason." | src/travel_adjudication/service.py:89 | live quarantine list
- "Some odd values still parse, and other kinds of bad value are not caught this way." | src/travel_adjudication/service.py:89 | read sync(): only ValueError is caught
- "The sync does not delete applications." | src/travel_adjudication/service.py:76 | live: L0036 stayed after Sync
- "A migrated row removed from the old system shows as orphaned for a person to review." | src/travel_adjudication/service.py:109 | live orphaned_in_new
- "Reconcile can still report in sync while orphans remain." | src/travel_adjudication/service.py:131 | live: in_sync true with L0036 orphaned
- "Decisions come from rules." | src/travel_adjudication/service.py:136 | read evaluate()
- "A passport that expires less than 183 days after filing, or a student with no sponsor, is denied." | src/travel_adjudication/service.py:136 | pytest test_rules; read evaluate()
- "A tourist stay over 180 days, or two earlier denials, goes to an officer." | src/travel_adjudication/service.py:136 | read evaluate(): 2 or more denials refer
- "A deny wins." | src/travel_adjudication/service.py:136 | read evaluate()
- "Deciding twice in a row adds nothing." | src/travel_adjudication/service.py:154 | pytest test_same_inputs_record_one_decision
- "If the latest decision matches, it is returned." | src/travel_adjudication/service.py:154 | read adjudicate()
- "A decision is marked stale while the application differs from the source row it was made on." | src/travel_adjudication/views.py:37 | pytest test_decision_goes_stale_when_the_source_row_changes

## Not run

- Run with port 8080: run on port 8132 instead.
- PostgreSQL: not run here.

## Pictures

Pending.

## Unsure

None.
