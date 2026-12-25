# Claims

- "The simulation judges the model's plan." | src/alert_desk/planner.py:34 | stub replies: unknown id and plain text discarded; more_workers rejected; two changes "more than needed"
- "A reply must give a list of known change names, then the simulation marks it accepted, rejected or more than needed." | src/alert_desk/ai.py:42 | same stubs
- "The model's reason text is not checked, and a badly shaped reply can fail the request." | src/alert_desk/ai.py:42 | stub with reason "Reaches 100%" shown; {"changes":[{}]} gave HTTP 500
- "The model's update gets a number check." | src/alert_desk/ai.py:96 | live page showed a draft rejected for "50"; stub "Reached 42." replaced, "ninety percent" kept
- "Numbers spelled as words pass, and so does a real figure used wrongly." | src/alert_desk/ai.py:86 | stub "ninety percent" and "failed 5%" both kept
- "Approval checks the plan first." | src/alert_desk/api.py:129 | POST /api/approve carrier with no change gave 409; oversized quiet plan approved
- "The recommendation needs no model." | src/alert_desk/planner.py:23 | GET /api/recommend for all five scenarios with no model
- "Code simulates the 16 combinations of four changes and picks a smallest one that meets the target." | src/alert_desk/planner.py:27 | recommend returned tried 16
- "The tile "Reached within 5 minutes" reads 0%." | src/alert_desk/sim.py:254 | live page showed 0%
- "A separate lane for urgent alerts lifts it to 99.5%, and "The tradeoff" shows the other mail finishing later." | src/alert_desk/sim.py:254 | live page: 99.5%, other mail 10:50 to 12:50

## Not run

- Nothing skipped. Try it steps were run on the live address.

## Pictures

- Pending, added later by script.

## Unsure

- None.
