# Claims

- "Citations are checked after the model answers." | src/kgguard/kit.py:52 | read judge(); pressed Try a risky change by hand on the live page: BLOCKED with FAIL rows
- "A cited fact must be one the search returned, within the role's clearance and at most 90 days old." | src/kgguard/domain.py:121 | python -m kgguard.evaluate: guard 6/6; hand proposal on the live page failed the retrieved and permitted rows
- "The answer mode has to be honest." | src/kgguard/domain.py:130 | evaluate case "model claims a full answer": blocked
- "If some returned facts are withheld, the mode must be partial. If none can be used, it must be refuse." | src/kgguard/domain.py:130 | rule_proposal run for four roles and six questions
- "Leaving out a fresh, permitted fact also fails." | src/kgguard/domain.py:133 | evaluate case "model drops a permitted fact": blocked
- "It runs without a model." | src/kgguard/kit.py:84 | run locally with no LLM_GATEWAY_URL: /health gateway_configured false; unreachable gateway covered by tests/test_app.py
- "The search returns five facts, and four of them are above a contractor's clearance." | src/kgguard/domain.py:22 | live page: Facts in context 5, Above clearance 4

## Not run

- `pip install` was run with `uv pip install -e ".[dev]"` in a clean Python 3.11 environment. A run with a real gateway was done on the live page only.

## Pictures

Pending.

## Unsure

None.
