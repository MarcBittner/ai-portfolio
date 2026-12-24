# Claims

- "A planned move does not bury an earlier pickup." | src/yarddesk/rules.py:35 | pytest test_dig_out_never_buries_an_earlier_pickup, passed
- "Known kinds of bad row are held back with a reason." | src/yarddesk/load_appointments.sql:14 | live demo Terminal data: six kinds of reason listed; TestClient: a 30 February row answered 500, the stated limit
- "The saving is replayed, not added up." | src/yarddesk/rules.py:53 | TestClient: accepted every job, with_plan 0 against 24; live demo showed 4 rehandles avoided
- "The planner decides." | src/yarddesk/api.py:91 | live demo accept and skip
- "The top row shows 15 truck pickups and 24 rehandles at the gate if nothing moves." | src/yarddesk/seed.py:11 | live demo after Reset shift
- "Press **Accept moves** on the first job, and the rehandles left fall from 24 to 20." | src/yarddesk/api.py:91 | live demo
- "The good one moves a truck to 06:10; the bad one appears under **Held back from the plan** with its reason." | src/yarddesk/static/app.js:1 | live demo
- "It listens on port 8080." | src/yarddesk/__main__.py:5 | read the default
- "**Extra rows:** one load takes up to 20 rows and 2,000 characters of container, pickup time and trucker, and the demo keeps up to 200 raw appointment rows." | src/yarddesk/api.py:112 | read the two limits
- "**Planner:** greedy, one job at a time, on an 8 by 4 block with stacks up to 4 high." | src/yarddesk/rules.py:2 | read MAX_TIER and the block ranges

## Not run

- `python -m yarddesk` was not run against a server on localhost; tests and the API were run against a local PostgreSQL over a socket. No Docker image was built.

## Pictures

pending

## Unsure

none
