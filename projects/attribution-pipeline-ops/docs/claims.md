# Claims and how each was checked

- "Press **Investigate**. The flash-sale incident is already selected. Cells appear one by one, and the conclusion says that node pool "pool-spot-b" explains 90% of the bad batches." | src/pipe_ops/agent.py:256 | live page in Chromium: flash sale preselected, conclusion read "explains 90% of the bad events"
- "Open **Eval**. A table scores the agent on 48 generated incidents." | src/pipe_ops/evaluate.py:34 | live page: Eval showed 8 incidents for each of 6 kinds, all row 48
- "Code picks the cause, not the model." | src/pipe_ops/agent.py:92 | ran investigate() with no gateway set: same headline as the live page with a model
- "Limit: the incidents are generated, with faults planted by this project's own code." | src/pipe_ops/events.py:102 | read the generator, which holds each fault
- "A model summary is checked before it shows." | src/pipe_ops/narrate.py:38 | tests/test_narrate.py: missing cell, no citation and invented number are rejected; 61 tests passed
- "It is dropped if no cell id stands alone in brackets, such as [c1], if an id written that way is missing, or if a number is not in the findings (2 and 3 pass)." | src/pipe_ops/narrate.py:45 | ./run.sh test (test_narrate.py cases)
- "Limit: it misses forms such as .75 and does not read meaning, so a muddled sentence is shown." | src/pipe_ops/narrate.py:38 | live page: a model sentence saying the error rate "is 90% higher inside compared to outside" was shown as checked
- "A model query is held to fixed lists." | src/pipe_ops/query.py:30 | live page: a model reply with an unknown op was replaced by the keyword translator, with a label; POST /api/query with unknown column, calc and group gave 422
- "Approving changes only a record." | src/pipe_ops/api.py:128 | approve twice on a local TestClient: audit entry, then 409
- "**Limits:** investigations and the audit log live in memory." | src/pipe_ops/api.py:25 | read the code; no database or file is written by the app

## Not run

- "live page" results in this file come from the earlier session of this batch. In the later session the network refused the live address; a second reader checked the Try it steps on a local server, clicked through in a headless browser.
- Step 5 on the live page and all other Try it steps were run. `./run.sh serve` was not started on its own; the app was driven with TestClient and on the live address. `./run.sh setup`, `test` and `eval` were run on a copy.

## Pictures

- Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

- Nothing kept that could not be tried or read in the code.
