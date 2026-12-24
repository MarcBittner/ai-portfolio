# Claims

- "AI agents can fail in ways a request log does not show." | src/agentspans/fleet.py:83 | live: the loop hour alerts on cost with few failed runs
- "**Code decides, the model gives a second reading.**" | src/agentspans/analyze.py:82 | run with model off: diagnosis and plan appear
- "**Disagreement stops the automatic run.**" | src/agentspans/runbooks.py:26 | stub model naming another cause: needs_approval
- "**A model answer must cite real evidence.**" | src/agentspans/diagnosis_llm.py:34 | tests for unknown label and missing id
- "The limit: its numbers, claims and ids written another way are not checked." | src/agentspans/diagnosis_llm.py:32 | tests for a missing id; stub replies with "999 years [e1]" and "[E9]" were accepted
- "**Sampling is decided after the run ends.**" | src/agentspans/analyze.py:151 | live slider and tests
- "With the keep rules on, runs with an error, over 5 seconds or with more than 5 tool calls are kept." | src/agentspans/analyze.py:155 | eval: 719 of 719 failed runs kept at 5%
- "Approving, rejecting or undoing only adds a log line." | src/agentspans/api.py:72 | read decide(): only _log is called
- "The name you type at approval is shown to all visitors, so do not type a real one." | src/agentspans/api.py:83 | read audit(): the newest 8 entries, no sign-in
- "The rules name the right cause in 48 of 48 generated hours." | src/agentspans/evaluate.py:12 | python -m agentspans.evaluate: 12/12 in each class
- "Some malformed replies fail the request." | src/agentspans/gateway.py:33 | stub reply with an empty choices list: HTTP 500
- "Storage cost falls, and both alerts stop firing." | src/agentspans/analyze.py:164 | live: $2,700 to $117 a month, alerts 2 of 2 to 0 of 2
- "**Alerts:** more than 10% of an agent's runs failing in the last 30 minutes, or cost per run doubled." | src/agentspans/analyze.py:57 | read alerts_for(); 6 of 60 runs raises none, 7 does

## Not run
- `git clone` in Run it: the repository was already checked out; the other commands were run in a copy of the folder.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure
None.
