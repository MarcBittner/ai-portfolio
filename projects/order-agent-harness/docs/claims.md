# Claims

- "The model has two small jobs." | src/orderharness/agents.py:91 | live run of the ambiguous order: row showed model choice
- "The draft wording is checked." | src/orderharness/agents.py:238 | eval case "model text with a number is rejected"
- "Model text holding a digit, a dollar sign or a percent sign is replaced by a template." | src/orderharness/agents.py:239 | read
- "Tool calls pass one gate." | src/orderharness/harness.py:66 | live hostile email: quarantined
- "Writes wait for a person." | src/orderharness/agents.py:250 | live: rep refused (403), manager wrote
- "a second approval of a finished run is refused" | src/orderharness/runs.py:49 | read; eval "approving twice writes one order and one email"
- "Order, delivery slot, reply and account note are proposed first, and a second approval of a finished run is refused." | src/orderharness/runs.py:49 | pytest
- "A test breaks each guardrail." | tests/test_core.py:126 | pytest 18 passed
- "Switching off any listed guardrail makes at least one eval case fail." | tests/test_core.py:127 | pytest; live: approval_gate off gave gate FAIL
- "Storage: runs are in memory, the latest 200, each with its own copy of the data." | src/orderharness/api.py:21 | read

## Not run
- `python3 -m venv .venv` and the uvicorn line: the writing machine's Python has no venv pip support; installed with uv, ran pytest (18 passed) and the evals (20/20). Try it was pressed on the live address.

## Pictures
- pending

## Unsure
- none
