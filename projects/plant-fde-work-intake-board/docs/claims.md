# Claims

- "The model reads fields and code does the scoring." | src/fdeboard/ask.py:28 | stub model server returning hours 200: fields used, priority computed by score.py
- "The digital-data field is converted loosely, so the text "false" counts as true." | src/fdeboard/extract.py:73 | stub returned data_source_digital "false": accepted as true
- "Some replies are thrown out whole." | src/fdeboard/extract.py:57 | stub returned extra key, loss "magic", hours 201, system TOASTER: each gave source rules, rejected true
- "An extra key, an unknown loss name, hours outside 0 to 200 or a system not on the list means the rules answer instead, and the page says so." | src/fdeboard/extract.py:58 | same four stub replies
- "A reply may leave fields out and gets unknowns or defaults for them." | src/fdeboard/extract.py:72 | stub returned {}: accepted, loss and hours null, scope single-process
- "A reply in an unexpected shape can fail the request." | src/fdeboard/llm.py:38 | stub returned {"loss": []} and empty choices: HTTP 500
- "Some reports are set aside, not ranked." | src/fdeboard/plan.py:18 | posted a cafeteria sign, a press report without hours, a whole-plant ask: not_a_digital_opportunity, needs_baseline, split_first
- "A shipped fix waits four weeks for a verdict." | src/fdeboard/metrics.py:16 | GET /api/shipped: the 3-week case is too_early
- "Then the average of the last three weeks is graded by the share of the predicted gain that arrived: on track from about 80%, partial from half, otherwise missed." | src/fdeboard/metrics.py:18 | GET /api/shipped and reading review()

- "Score: 50% impact (hours a week, capped at 15), 30% feasibility and 20% fit." | src/fdeboard/score.py:6 | weights 0.5, 0.3, 0.2 read in code; test_score_weights_and_bounds passed

## Not run

- Nothing skipped. Try it steps were run on the live address (triage, why this score, Read it, shipped, evaluation).

## Pictures

- Pending, added later by script.

## Unsure

- None.
