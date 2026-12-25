# Claims

- "Rules decide." | src/release_gate/review.py:105 | pressed the seeded review twice on the live address: same 6 findings
- "Rollback needs two windows." | src/release_gate/rollout.py:19 | live address: slow-leak held, bad-deploy rolled back; tests/test_core.py
- "A spent budget stops promotion." | src/release_gate/rollout.py:25 | live address: budget-spent held at 25%
- "Unknown means deny." | src/release_gate/agents.py:29 | live address: code-review-bot rollout denied; unknown agent and env read in code and tests
- "A burn rate is the error rate divided by the 0.1% that the 99.9% target allows." | src/release_gate/rollout.py:12 | read the code
- "With a tenth or less of the error budget left, the gate holds, unless both burn rates call for a rollback." | src/release_gate/rollout.py:25 | read the order of the branches

## Not run

- python3 -m venv and pip install as printed: this machine has no ensurepip, so uv made the environment and installed.
- infra/main.tf.

## Pictures

Pending.

## Unsure

None.
