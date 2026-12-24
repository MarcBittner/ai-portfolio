# Claims

- "18 labelled cases check outcome, route, the tool sequence and what the reply says or leaves out." | src/orderstatus/evals.py:26 | GET /api/eval returned total 18
- "Each of the four guardrails has a case that fails when it is off." | tests/test_app.py:16 | GET /api/eval?disable=<guard> for ownership, note_scan, grounding, handoff failed the gate
