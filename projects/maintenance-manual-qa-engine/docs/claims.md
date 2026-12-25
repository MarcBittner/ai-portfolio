# Claims checked for the README

- "A model reply is checked before it is shown." | src/mmqa/agent.py:90 | tests/test_core.py model accept and reject
- "Warnings are attached by code." | src/mmqa/agent.py:98 | live: filter question returned the warning
- "A procedure stays in one piece." | src/mmqa/chunk.py:27 | live: layout answer held the whole procedure
- "It can decline to answer." | src/mmqa/agent.py:74 | live: warranty question declined at 0%
- "Eval: Four setups scored on 28 questions, with a pass or fail gate" | src/mmqa/evals.py:54 | live /api/eval, gate passed
- "Gate: the layout-aware, hybrid and rerank setup must reach 0.9 for hit@3, 0.8 for mean reciprocal rank and 0.85 for answers, decline the four uncovered questions and decline no covered one." | src/mmqa/evals.py:14 | read GATE
- "Privacy: there is no sign-in." | src/mmqa/api.py:35 | read the routes
- "With no table lookup, it declines when 60% or less of the question's main words are found in the top three passages, their titles and manual names." | src/mmqa/search.py:124 | live trace
- "A reply with no citation, or with a run of digits found in no retrieved passage, is replaced by the passage." | src/mmqa/agent.py:55 | read _validate(); tests

## Not run
- The Try it steps were sent to the live server's API; the page was not clicked in a browser.
- The model box with a real gateway.
- The uvicorn command itself.

## Pictures
- pending

## Unsure
- none
