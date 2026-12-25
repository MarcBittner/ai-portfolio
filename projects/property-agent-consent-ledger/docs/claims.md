# Claims

- "The agent gets the user's rights, limited to its own tool list." | src/consent_ledger/core.py:96 | live: tenant job denied, hidden orders blocked
- "A step needs a tool the agent has, a parcel the user holds and a right the user holds." | src/consent_ledger/core.py:99 | live: tenant, neighbor and receipt jobs
- "The limit: the demo has no sign-in, so the user is whoever the request names." | src/consent_ledger/api.py:58 | POST /api/run takes actor in the body
- "Steps that act for the user wait for approval." | src/consent_ledger/core.py:163 | live: quotes job waits before the first request
- "The limit: one button can approve the remaining steps together." | src/consent_ledger/core.py:182 | live: Approve all remaining steps
- "Resume does not repeat a finished call." | src/consent_ledger/core.py:154 | live: worker job, Repeats skipped 1
- "Each log entry holds the hash of the one before it." | src/consent_ledger/core.py:81 | live log, tests/test_core.py
- "An edited entry fails the check." | src/consent_ledger/core.py:87 | live: Edit an old entry, then verify
- "The limit: the hash uses no secret, and cutting entries off the end is not detected." | src/consent_ledger/core.py:87 | read of verify(): only seq, prev and own hash are compared
- "so another visitor who names a run can read or approve it." | src/consent_ledger/api.py:69 | read of the routes: no owner check
- "Five sample jobs, and each step with its decision and the rule behind it" | src/consent_ledger/core.py:41 | live page: five buttons
- "Ten cases with a stated expected result, run against the same code" | src/consent_ledger/core.py:213 | live: 10/10 passed
- "also schedules a follow-up in three days." | src/consent_ledger/core.py:130 | live: schedule_followup {"days":3}

## Not run

- none of the Try it steps; all run on the live address

## Pictures

- pending

## Unsure

- none
