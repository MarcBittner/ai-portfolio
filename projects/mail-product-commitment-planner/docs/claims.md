# Claims checked for the README

- "Finish weeks come from written rules." | src/planner/engine.py:25 | live POST /api/evaluate on the sample
- "A hopeful plan is called out." | src/planner/engine.py:75 | tests/test_app.py::test_optimistic_unplanned_share_is_challenged
- "A team that plans more than 2 points less unplanned work than last quarter is listed in the update." | src/planner/engine.py:75 | read the rule
- "The counts read 2 late, 2 missing an owner or support and 1 AI feature not ready." | src/planner/data.py:24 | live
- "It reads 8 of 10 commitments on time and lists the two risks." | src/planner/engine.py:90 | live
- "Privacy: there is no sign-in." | src/planner/api.py:47 | read the routes
- "Each team works its list in order, and an item starts after the work it needs that is still in the quarter." | src/planner/engine.py:24 | live: policy controls waited for sign-on
- "A late item carries a reason." | src/planner/engine.py:51 | live: both reasons seen
- "An AI feature in this quarter is flagged while a box is unticked." | src/planner/engine.py:55 | live: ticking cost dropped the count to 0

## Not run
- The Try it steps were sent to the live server's API with the same changes to the plan; buttons were not clicked in a browser.
- The uvicorn command itself.

## Pictures
- pending

## Unsure
- none
