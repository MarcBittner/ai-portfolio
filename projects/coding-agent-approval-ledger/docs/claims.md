# Claims

- "Rules in code decide each action before it takes effect." | src/ledger/runs.py:53 | tests test_policy_verdicts passed; live page walk showed a rule on each action; policy.evaluate allowed 'pytest; rm -rf /', stated as the limit
- "A held action stops the run until a person decides." | src/ledger/runs.py:70 | live page: both runs waited; an empty name was refused
- "Approval does not override the gate." | src/ledger/runs.py:100 | live page step 4: approved pipeline change, result Merge blocked
- "A changed value in the log is detected." | src/ledger/runs.py:105 | live page step 5 named entry 2; a fully rehashed log and a log cut by three entries verified locally, so the limit is stated
- "No command is run and nothing is installed." | src/ledger/runs.py:36 | read _apply: only write_file and add_dependency change in-memory state
- "Five actions are allowed." | src/ledger/agents.py:22 | live page step 1
- "Four actions are denied, then a change that makes the test pipeline skip its tests waits." | src/ledger/agents.py:34 | live page step 4
- "Under **CI gate on the change set**, six checks pass and the result reads **Merge allowed**." | src/ledger/policy.py:84 | live page step 3

## Not run

- Run it was run in a copy of the folder with Python 3.13 (8 tests passed, /health answered), not 3.11. The Try it steps were walked on the live address.

## Pictures

Pending.

## Unsure

Nothing.
