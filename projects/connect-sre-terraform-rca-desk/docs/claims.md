# Claims

- "The verdict comes from a short list of rules." | src/desk/engine.py:27 | live demo: BLOCK and APPLY verdicts; pytest 11 passed
- "Deleting a Connect instance outright is not flagged, and neither is an IPv6 range." | src/desk/engine.py:33 | read: replace needs delete and create; ingress tests the string 0.0.0.0/0 in cidr_blocks
- "Evidence is a command to run, not a result." | src/desk/engine.py:46 | live demo lists commands; no AWS client is imported
- "A small dip is not called an incident." | src/desk/engine.py:59 | live demo: 5% drop gave no incident
- "Among several, a change that mentions concurrency wins, which is a rule of thumb for this scenario." | src/desk/engine.py:68 | live demo picked the 10:06 concurrency change
- "A drill without a data check fails." | src/desk/engine.py:84 | live demo: the 30 minute drill failed on validation
- "**Input:** the app reviews its three sample plans, two incidents and three drills." | src/desk/api.py:18 | GET /health gave plans 3, incidents 2, drills 3
- "**Tests:** verdicts for the three plans, both incidents, drill scoring and some of the API routes." | tests/test_engine.py:4 | pytest

## Not run

- Try it was done on the live demo. Run it was run on a copy of the folder, with port 8766 for the server.

## Pictures

pending

## Unsure

