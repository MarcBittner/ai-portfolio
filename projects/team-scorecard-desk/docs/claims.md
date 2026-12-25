# Claims

- "A model can add a concern but cannot remove a pattern finding." | src/scorecard_desk/api.py:64 | live demo PR-412: model concern added, gate HUMAN REVIEW; decide at api.py:83 recomputes rule findings only
- "Approving against that recheck needs a reason of 10 characters or more." | src/scorecard_desk/api.py:84 | live demo PR-421: Approve with no reason refused
- "A model finding must point at a line the change added." | src/scorecard_desk/llm.py:68 | pytest test_model_cannot_point_outside_the_change
- "Numbers in a drafted note are compared with the computed plan, and a mismatch rejects it." | src/scorecard_desk/llm.py:92 | pytest test_note_check
- "Six services graded Bronze, Silver, Gold or none, with the rules each one fails" | src/scorecard_desk/catalog.py:3 | live demo Scorecards
- "The list below shows the eight rules it fails, starting with a missing owner." | src/scorecard_desk/catalog.py:23 | live demo click on webhook-relay
- "The product's ask is over capacity by 7 engineer-weeks." | src/scorecard_desk/plan.py:33 | live demo Quarter plan: Over by 7
- "Scores the pattern checks on ten sample changes" | src/scorecard_desk/evalrun.py:6 | evalrun.rules_eval(): 10 rows

## Not run

None of the Try it steps.

## Pictures

Pending.

## Unsure

Nothing.
