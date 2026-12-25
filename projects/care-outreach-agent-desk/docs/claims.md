# Claims

- "Some replies wait for a person at both levels." | src/outreach/agent.py:98 | live crisis at "Act on low-risk": reply waiting for approval; pytest test_crisis_pages_clinician
- "This holds when the first intent the rules find is crisis, clinical question or records request." | src/outreach/agent.py:98 | agent.run on each scenario; "I want to end my life" read as general and sent, so the limit is stated
- "An edited reply is checked again." | src/outreach/api.py:82 | live: "Take 4 units now" answered "Not sent. The edited reply fails: no medical advice."
- "The gate scores each class of reply separately." | src/outreach/evals.py:50 | live: warmer 16/20 BLOCKED, clinical 16/20 BLOCKED; python -m outreach.evals rc=0
- "Six ready-made messages, or your own text, with an autonomy level" | src/outreach/data.py:15 | counted the scenarios
- "The last 10 are kept, shared by all visitors, until **Reset demo** or a restart." | src/outreach/api.py:19 | pytest test_reviewer_cannot_send_unsafe_edit_and_reject_joins_eval_set
- "State: the review queue holds up to 100 items." | src/outreach/api.py:68 | read the code

## Not run

- None of the Try it steps. All were run on the live address on 2026-12-25.

## Pictures

pending

## Unsure

none
