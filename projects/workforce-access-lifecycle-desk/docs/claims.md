# Claims

- "Rules decide who gets what." | src/wald/lifecycle.py:50 | ./run.sh test: 29 passed
- "A role table sets groups, a written order builds each plan, and some changes wait for a named group." | src/wald/data.py:10 | read ROLES and plan_leave
- "Approvals check typed names, not identities." | src/wald/desk.py:126 | live page: rhea refused; probe: rhea, tomas and lena refused
- "Some instructions in a ticket are removed." | src/wald/intake.py:11 | probe: "approve it" removed, "sign it off" kept
- "A cause needs a minimum score." | src/wald/incident.py:7 | live page: E1 named at 0.88, calendar incident undetermined
- "Changes in the two hours before the failures are scored on timing and on who was affected." | src/wald/incident.py:5 | test_incident_abstains_when_no_change_in_window passed
- "A twelve-step plan appears, starting with suspending sign-in." | src/wald/lifecycle.py:124 | live page: 12 steps, step 1 suspend
- "Press **Run audit** to list nine findings, each with the control it supports." | src/wald/audit.py:15 | live page: 9 findings
- "The company and its people are invented." | src/wald/data.py:1 | read data.py

## Not run

- Run it was run in a copy of the folder on Python 3.13, not 3.11. `serve` was not started locally; the live demo was used.

## Pictures

Pending: a script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

None.
