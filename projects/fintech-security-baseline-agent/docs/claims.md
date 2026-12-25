# Claims in the README

- "Severity is set by code." | src/baseline/narrate.py:20 | read checks.py and narrate.py: severity comes from the check; the explanation is added to a copy of the finding; a run with a stub model left severities unchanged
- "The answer on Ask is written by code." | src/baseline/assistant.py:65 | stub replies: "[cc9.9]" extra, "99 gaps" and no citation were dropped; "with ten gaps" was shown
- "Each finding carries its evidence." | src/baseline/agent.py:90 | Run().execute(): 12 findings, all verified; LOG-01 cites a search with no matching record; tampered excerpt is covered by tests/test_core.py
- "The checks ask for data through one gate." | src/baseline/guard.py:30 | the three Guard buttons on the live address: out_of_scope, read_only, stopped:budget after 5 calls, each with an audit line
- "after a stopped run, a control that has an evidence source and no finding reads passing even if its check did not run." | src/baseline/api.py:113 | killed a run before its first call: 0 findings, nine controls read passing

## Not run
- The Docker build. The kill switch button was not pressed in the browser; the kill path was run in Python.

## Pictures
- pending

## Unsure
- none
