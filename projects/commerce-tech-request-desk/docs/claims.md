# Claims

- "Score and route come from written rules." | src/request_desk/scoring.py:11 | tests passed (4); live walk showed score and route per request
- "A quarter of the capacity is held back." | src/request_desk/scoring.py:8 | live page: 45 of 45 usable days at 60
- "The plan fills only 75% of the days given." | src/request_desk/scoring.py:8 | RESERVE is 0.25; live page at 160 days showed 120 usable
- "A deferred request is listed with a reason." | src/request_desk/scoring.py:61 | live page Deferred list
- "Compliance and outage work is routed to build." | src/request_desk/scoring.py:36 | test_routes passed; read the question branch above it
- "Under **Deferred**, the loyalty module shows \"needs 45 days, 5 left\"." | src/request_desk/store.py:27 | live page step 2
- "Visitors share one list." | src/request_desk/api.py:16 | one Store object serves all requests

## Not run

- Run it was run in a copy of the folder with Python 3.13 (4 tests passed, /health answered on a changed port), not 3.11. The Try it steps were walked on the live address.

## Pictures

Pending.

## Unsure

Nothing.
