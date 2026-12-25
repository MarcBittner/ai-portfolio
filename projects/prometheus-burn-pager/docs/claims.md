# Claims

- "Rules decide which fix may run." | src/burnpager/api.py:110 | local: rollback allowed for checkout, refused for course progress
- "A model answer is checked for form." | src/burnpager/investigate.py:49 | tests/test_core.py test_model_answer_is_checked passed; no model connected in the run
- "A runbook draft with a stray number is dropped." | src/burnpager/ops.py:62 | tests/test_core.py test_runbook_drops_invented_numbers passed
- "Paging needs two hot windows." | src/burnpager/slo.py:95 | local: ticket row not firing with one window hot
- "The action must match the cause the rules name." | src/burnpager/ops.py:38 | local: refused rollback
- "Press "Sign-in spike, 3 minutes"." | src/burnpager/sim.py:58 | local: pressed
- "Five invented incidents" | src/burnpager/sim.py:36 | local: five buttons
- "Five actions, checked against the cause; each command is shown and not run" | src/burnpager/ops.py:9 | local: five buttons

## Not run
The steps were run on a local copy with the built-in evaluator; no public demo is running and there is no Prometheus binary here. The Run it block was run in a fresh copy with the virtual environment made by uv. No model was connected.

## Pictures
Pending.

## Unsure
- "Prometheus inside the container image" was read in the Dockerfile, not built.
