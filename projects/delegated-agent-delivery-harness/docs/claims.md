# Claims checked for the README

- "The model proposes and code decides." | src/harness/runs.py:100 | a model-shaped reply naming read_secret and an infra write was denied both (test_api.py); replies `[]`, empty choices and null content returned HTTP 500
- "The agent gets no more than its developer holds." | src/harness/policy.py:42 | ran Noor on the canary scenario on the live page: merge and deploy denied
- "A flagged document puts a person before later merges and deploys." | src/harness/policy.py:70 | ran button 3 live; a model-shaped plan that skipped read_context finished with no approval
- "Changes are kept small." | src/harness/policy.py:60 | write of 5000 identical new lines allowed and counted as 1; copies of a line already in the file counted as 0
- "An edited audit entry shows up." | src/harness/audit.py:24 | pressed the tamper button live; a log with the last entry removed verified as intact
- "Scores the gate on 36 hand-labelled tool calls" | src/harness/evaluate.py:8 | GET /api/eval on the live page: 36
- "The gate refuses a write that passes three files or 40 changed lines." | src/harness/standard.py:6 | tests and the gate evaluation
- "Above 1% the deploy is rolled back." | src/harness/runs.py:9 | canary scenario at 4.8% rolled back; 0.2% promoted
- "**Flow:** at double implementation speed, delivery goes from 50 to 56 changes a week and review becomes the tightest stage." | src/harness/evidence.py:61 | flow(2.0, 1.0) and flow(1.0, 1.0)
- "**Limits:** the server keeps the latest 200 runs, and there is no login." | src/harness/runs.py:10 | read Store.add
- "Nothing is really merged or deployed." | src/harness/sandbox.py:1 | read runs.py and sandbox.py: files are dictionaries in memory

## Not run

The model box was tried on the live address for the runbook scenario; the reply to the email scenario was not captured.

## Pictures

Pending.

## Unsure

None.
