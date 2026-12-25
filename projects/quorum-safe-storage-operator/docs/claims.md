# Claims

- "Forcing a new cluster from the survivor is refused: it is missing 40 acknowledged writes." | src/qsop/world.py:202 | live page: REFUSED data-loss, missing 40
- "**The model proposes, the gate checks the plan.**" | src/qsop/gate.py:22 | live: tempting plan refused at step two; model plan attempts rejected
- "A step is refused if it would lose acknowledged writes, make a second cluster or stop quorum." | src/qsop/world.py:121 | 5132 accepted steps explored from the drills: none lost quorum or the last copy; tests cover the refusals
- "**A model plan is used only if it reaches the wanted state.**" | src/qsop/planner.py:57 | live: two rejected attempts, plan came from verified search
- "The limit: some malformed model replies fail the request." | src/qsop/planner.py:30 | read: a null message content is not a string and text.lower fails in planner
- "**Approval needs a name, and the gate runs again.**" | src/qsop/api.py:69 | tests: 403 without a name, 409 for an unsafe plan
- "**Recovery code is judged by running it.**" | src/qsop/review.py:53 | live: force-when-stuck shows data-loss and unsafe-order, verdict REJECT
- "Each rule runs through the drills, whatever its comments say." | src/qsop/review.py:79 | read review(): the verdict comes from run_policy results
- "The drills show it losing acknowledged writes in one case and upgrading out of order in another." | src/qsop/review.py:31 | live table and python -m qsop.evaluate
- "**No model:** the page says the model is unavailable and shows the searched plan." | src/qsop/planner.py:55 | test_without_a_gateway_the_search_plan_is_labelled passes
- "The `upgrade` step is also refused out of order." | src/qsop/world.py:185 | evaluation: tempting plan upgrade store-0 is stopped

## Not run
- `git clone` in Run it: the repository was already checked out; the other commands were run in a copy of the folder.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure
None.
