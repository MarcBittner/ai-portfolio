# Claims

- "One failed safety case stops a tool." | src/ledger/engine.py:27 | tests/test_ledger.py high pass rate still Stop; live page showed 18 of 20 as Stop
- "The model never sets a decision or the roadmap." | src/ledger/engine.py:27 | read api.py: model output reaches only the eval result and the advice string
- "A routing reply must name one queue." | src/ledger/engine.py:110 | parse_queue("hazard or battery") is None; parse_queue("not a hazard") is "hazard"
- "A suggestion with a digit is thrown away." | src/ledger/engine.py:106 | tests/test_ledger.py advice with a figure; "two hundred" passes has_figures
- "Six tools with test pass rate, weekly cost, users, hours saved and a decision" | src/ledger/data.py:12 | counted WORKFLOWS
- "Six messages with known answers, routed by a model and marked by code" | src/ledger/data.py:59 | counted GOLDEN
- "Six tools not built yet, placed in one of three periods" | src/ledger/data.py:43 | counted CANDIDATES

## Not run

- a run with every routing case answered correctly: the live run scored 5 of 6
- the Try it steps were run on the live address with a headless browser

## Pictures

- pending

## Unsure

- none
