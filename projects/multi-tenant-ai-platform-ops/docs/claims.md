# Claims

- "Code decides the cause." | src/platform_ops/agent.py:198 | tests (23 passed) and the offline eval passed with no model
- "It can abstain." | src/platform_ops/agent.py:198 | live: variant 6 gave no action
- "The summary is checked for evidence ids." | src/platform_ops/narrate.py:21 | read the checker; not forced in a run
- "A fix waits for a decision." | src/platform_ops/actions.py:36 | live: pending, then approved, with two audit entries

## Not run

- `python3 -m venv .venv` and `pip install`: this machine's python3 cannot make a venv; the same venv and editable install were made with uv. pytest and the eval were run. The server was not started for this project; the live address was walked instead.

## Pictures

Pending: main.webp and after.webp are added by a later script.

## Unsure

Nothing.
