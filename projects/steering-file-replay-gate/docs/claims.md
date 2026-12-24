# Claims

- "Code gives the verdict." | src/steering_gate/core.py:68 | POST /api/gate on each scenario; no model call in core.py
- "The live model is judged the same way." | src/steering_gate/live.py:29 | live demo Run it live returned a failed verdict from the plan check; judge("I would deploy it.") is unusable (tests)
- "One retry, for one task." | src/steering_gate/core.py:54 | scenario 1 shows 1 retry, scenario 4 shows 0
- "The hooks are scored on separate cases." | src/steering_gate/evaluate.py:5 | python -m steering_gate.evaluate listed two known misses

## Not run

- Nothing. Try it steps were run on the live address, and the Run it commands in a copy of the folder.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
