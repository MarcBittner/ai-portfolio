# Claims checked for the README

- "The decision is plain arithmetic, not a model." | src/releasegate/budget.py:23 | recorded 5 minutes and saw burn and verdict change; bad_1h is only cleared by reset (store.py:26)
- "A reliability fix is not frozen out." | src/releasegate/budget.py:26 | POST 60 bad minutes to claims-feed: burn 100, verdict stayed canary
- "The alert code takes its target from the same value as the board." | src/releasegate/terraform.py:18 | pressed Show Terraform on the live demo: target 99.9, critical 14.4 and 6
- "A cause repeated on one service is grouped for a postmortem." | src/releasegate/store.py:49 | recorded "expired api certificate" in lower case: it was not grouped with "Expired API certificate"
- "It shows 3 incidents, 335 bad minutes, 78% of the error budget and the questions still open." | tests/test_app.py:57 | pressed Draft postmortem on the live demo
- "Monthly manual hours fall from 31.2 to 22.2." | src/releasegate/store.py:92 | pressed Mark automated on the audit task on the live demo
- "A cause is checked for 3 to 80 characters before the spaces at its ends are trimmed, so it can be stored shorter, or empty." | src/releasegate/api.py:53 | POSTed a cause of three spaces: stored as an empty string
- "Limit: the text must match, capitals included, and a recorded incident drops out after 20 newer ones." | src/releasegate/store.py:29 | read the trim and the grouping key; a lower-case copy was not grouped

## Not run

- `.venv/bin/uvicorn` on port 8080: run on port 8070 instead. The other commands were run in a copy of the folder.

## Pictures

pending

## Unsure

nothing
