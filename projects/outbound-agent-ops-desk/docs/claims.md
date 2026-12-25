# Claims

- "A change is replayed before it applies." | src/agentops/desk.py:85 | live: Drop personalisation was rejected
- "The same accounts are run with and without it, and it applies only if a check holds fewer drafts or more drafts pass, with no check holding more." | src/agentops/engine.py:180 | read replay(); ran the Desk in Python
- "Drafts are checked against the enriched record." | src/agentops/engine.py:60 | read review()
- "A held draft is not approved." | src/agentops/desk.py:61 | pytest
- "An approval request naming one is refused." | src/agentops/desk.py:61 | pytest
- "Permission changes are escalated." | src/agentops/desk.py:71 | live: Let the agent send without approval was escalated
- "Press **Approve and send passing drafts** again: the four targets are met." | src/agentops/engine.py:10 | ran approve, then the top change until empty, then approve: 60/55, 43/40, 25/25, 15/15
- "All four answered means qualified." | src/agentops/desk.py:102 | read; pytest

## Not run
- `python3 -m venv .venv` and the uvicorn line: the writing machine's Python has no venv pip support; installed with uv and ran pytest (12 passed). Steps 1, 2 and 5 were pressed on the live address; step 3 was run in Python against the same code.

## Pictures
- pending

## Unsure
- none
