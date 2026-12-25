# Claims

- "Not each question needs an agent." | src/orderstatus/agent.py:42 | live: Where is order A1001? showed route plain lookup
- "The model proposes, code decides." | src/orderstatus/agent.py:168 | live with the model ticked: trace showed the plan and the comparison
- "Code chooses the lookups from what the order needs, up to six." | src/orderstatus/agent.py:168 | read
- "Code checks the model's draft against the tool results." | src/orderstatus/agent.py:88 | pytest; eval grounding cases
- "Orders are readable by their owner." | src/orderstatus/tools.py:44 | eval privacy cases; live B2001 refused
- "A planted instruction in a carrier note is held back." | src/orderstatus/tools.py:64 | live Why is B2002 late?: note held back
- "Evals: 18 labelled cases check outcome, route, the tool sequence and what the reply says or leaves out." | src/orderstatus/evals.py:26 | python -m orderstatus.evals printed 18/18
- "Each of the four guardrails has a case that fails when it is off." | tests/test_app.py:16 | live: note_scan off gave gate fail 17/18; pytest 9 passed

## Not run
- `python3 -m venv .venv` and the uvicorn line: the writing machine's Python has no venv pip support; installed with uv, ran pytest (9 passed) and the evals. Try it was pressed on the live address except the B2001 and refund questions, covered by the evals.

## Pictures
- pending

## Unsure
- none
