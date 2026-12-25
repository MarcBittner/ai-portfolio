# Claims

- "The model only describes shots." | src/render_planner/shots.py:68 | stub gateway reply of four shots got durations from code; POST /api/plan takes secs from the caller, le=10
- "A model's shot list is checked before it is used." | src/render_planner/shots.py:68 | evalrun.attacks(): six bad replies rejected; "End credits roll" rejected; a www address without http accepted
- "Retries are priced in." | src/render_planner/catalog.py:47 | read options(); plan showed "Credits (with retries)"
- "The planner is scored against exhaustive search." | src/render_planner/evalrun.py:28 | planner_eval(): mean 0.9903, min 0.9485, 20 of 40 optimal, 0 over budget
- "On 40 random five-shot films it reaches 0.9903 of the best quality on average and 0.9485 at worst." | src/render_planner/evalrun.py:28 | Checks and eval tab showed these numbers
- "The plan says whether the deadline is met." | src/render_planner/planner.py:60 | third sample with the Wide Scenic box ticked: "deadline missed"
- "The plan costs 53.3 of 60 credits, 79.96 per finished minute, and meets its deadline." | src/render_planner/planner.py:57 | walked Try it step 2 in Chromium
- "Average quality falls from 0.744 to 0.607." | src/render_planner/planner.py:57 | walked Try it step 3 in Chromium

## Not run

- There is no live address. Try it was walked in Chromium on a local run.
- No real model gateway was called; replies were stubbed.
- Tests ran on Python 3.13, not 3.11.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
