# Claims

- "Code decides the ring verdicts." | src/patchguard/policy.py:58 | live walk step 1; pytest passed
- "A device counts as successful when its agent shows the target build and no error." | src/patchguard/policy.py:71 | read of evaluate()
- "The limit: a device on the target build with disk encryption off still counts." | src/patchguard/policy.py:71 | read: security-drift is counted in ok
- "A quiet agent is unverified." | src/patchguard/drift.py:9 | read of classify()
- "After more than 72 hours without a report, the device is not counted as successful." | src/patchguard/drift.py:10 | read of classify(); STALE_HOURS = 72
- "A model update is checked." | src/patchguard/triage.py:54 | read of guard()
- "It is rejected for device ids or error codes from another group, unsupported digits or a wrong action line." | src/patchguard/triage.py:54 | pytest and Eval: 7 of 7 draft cases
- "The limit: lowercase ids, claims in words and some digits get through." | src/patchguard/triage.py:69 | Python: "Reimage them all and fifty more are at risk." with a right action line was accepted
- "A query is linted before it runs." | src/patchguard/api.py:145 | live walk step 4
- "The linter refuses the patterns it knows, such as `SELECT *` or a file scan." | src/patchguard/osq.py:38 | live: both refused
- "Variants like a table alias with a star slip through." | src/patchguard/osq.py:50 | Python: "select h.* from hosts h" gave no lint finding
- "A proposal waits for approval." | src/patchguard/api.py:100 | live walk step 3
- "It lists a retry limit, a backoff and a first batch, but nothing is applied for real." | src/patchguard/api.py:122 | live walk step 3
- "The broad ring shows 88.9% on the console and 50% from the agents." | src/patchguard/fleet.py:37 | live walk step 1
- "1. Read the ring gate. The broad ring shows 88.9% on the console and 50% from the agents." | src/patchguard/fleet.py:37 | live walk step 1
- "Read the ring gate. The broad ring shows 88.9% on the console and 50% from the agents." | src/patchguard/fleet.py:37 | live walk step 1
- "The fleet of 72 devices and its failures are invented." | src/patchguard/fleet.py:67 | live walk

## Not run

- Nothing in Try it was skipped.

## Pictures

- Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

- None.
