# Claims

- "A model draft is checked before a person sees it." | src/lendgate/agent.py:67 | pytest 11 passed
- "The person is checked too." | src/lendgate/api.py:90 | live: adding a pre-approval sentence was blocked
- "The gate is scored per class." | src/lendgate/evals.py:52 | python -m lendgate.evals; live punchier change shows BLOCKED with per-class rows
- "A sent message is checked again after repricing." | src/lendgate/api.py:120 | live: switching the offer sheet flagged the sent message
- "A rejected draft joins the eval set." | src/lendgate/api.py:100 | read decide and evals.score

## Not run

- The server was not started with uvicorn on port 8080; tests and the eval ran, the steps were done on the live address.

## Pictures

pending
