# What was run to check the README

App run locally with `uvicorn toolgate.app:app`, steps pressed in Chromium with a script. Tests: `pytest -q`, 7 passed.

The commands under Run it were run as printed in a fresh copy (Python 3.13): the tests passed and the page answered on port 8080.

- "**Mass** passes at 877 g, but **Run time, one charge** fails at 105 min." | src/toolgate/data.py:50 | Ticked in the browser: Mass 877 g pass, Run time 105 min fail (142 minus 37)
- "A prediction does not open the gate." | src/toolgate/review.py:69 | Called `review` for each set of changes with each subset of retests: ready only when all ticked changes were retested
- "A ticked change blocks release until its retest is recorded, even when the predicted value meets the limit." | src/toolgate/review.py:65 | Five changes ticked, none retested: no failed requirement, 5 open items
- "The page has one button that records the stored result for every ticked change; it does not take in real measurements." | src/toolgate/static/index.html:25 | Pressed it with five changes ticked: all five became retested
- "Weight and cost come from the parts list." | src/toolgate/review.py:18 | Nothing ticked: 962 g and 37.10 USD, the sums of the table
- "These two tiles can read as a pass before any retest, because they are calculated from estimates and nothing is weighed." | src/toolgate/review.py:20 | Only the nylon housing ticked, not retested: 892 g, pass
- "A severe failure stays open even when it is unlikely." | src/toolgate/review.py:61 | Read, and set the head failure to occurrence 1 and detection 1 in a scratch run: still open
- "The factory record uses the same review as the page." | src/toolgate/review.py:88 | Record before the retest: DRAFT. DO NOT CUT TOOLING. After: RELEASED FOR TOOLING
- "**What passes:** with this data, one combination is ready: the five changes without the smaller battery, all retested." | tests/test_review.py:7 | Loop over all sets of changes and retests: one ready result

## Not run

- The live address: this session's network refuses it. The same steps were done on a local copy.

## Pictures

Pending: docs/main.webp and docs/after.webp.

## Unsure

Nothing left in the text.
