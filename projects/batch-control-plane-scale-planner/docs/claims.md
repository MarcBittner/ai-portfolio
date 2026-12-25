# Claims checked for batch-control-plane-scale-planner

- "What breaks if nothing changes" | src/scale_planner/static/index.html:24 | local run: the first section shows the parts with no changes applied
- "Code decides what is safe and what fits." | src/scale_planner/api.py:136 | local run: quick fix refused, safe but too small refused, full plan approved
- "A risky change needs its safeguard in the same plan, and each part's rounded use is compared with a 70% limit." | src/scale_planner/model.py:13 | local run of the three samples
- "A safeguard named by the model alone is dropped." | src/scale_planner/reader.py:88 | read; tests passed
- "\"Idempotency keys are not needed\" is counted as having them, and the Redis change then passes the safeguard check." | src/scale_planner/reader.py:30 | read() then gate() on that sentence: not blocked
- "Sign-off refuses an unsafe or undersized plan." | src/scale_planner/api.py:136 | local run: both refusals shown with reasons in the log
- "and late changes do not block it." | src/scale_planner/api.py:136 | local run: full plan approved with five late rows
- "At 10x growth, job database storage saturates first, in month 1." | src/scale_planner/model.py:202 | local run of the first table
- "Press **Check proposal** on the ready-filled quick fix. Three changes are blocked, each with the safeguard it lacks." | src/scale_planner/api.py:21 | local run
- "It shows 48 engineer-weeks of changes and marks which land late." | src/scale_planner/model.py:181 | local run: 48 engineer-weeks, late rows shown
- "A platform runs 100 million background jobs a day and expects far more within two years." | src/scale_planner/model.py:9 | read
- "up to 300 sessions of 50 entries" | src/scale_planner/api.py:17 | read
- "Among those that pass the safety rules and the 70% limit, it keeps the lowest sum of engineer time and a year of running cost." | src/scale_planner/model.py:196 | read



## Not run

- No model gateway was called; the page showed the offline rules and the template memo.
- There is no live deployment (its address answers 404), so the steps were run on a local server started by run.sh in a clean copy.
- `./run.sh test` was not run as written; the same pytest command passed in a clean install.

## Pictures

Pending: docs/main.webp and docs/after.webp are to be added by the picture script.

## Unsure

- Nothing kept.
