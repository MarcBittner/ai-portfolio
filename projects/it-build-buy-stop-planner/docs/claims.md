# Computed statements in the README, and what was run for them

- "The plan stops building the AI summary of medical records and buys it. The hours this frees go to the shared reports, which had no room before." | tests/test_api.py:31 | `pytest -q`, and the same clicks in a browser against the container
- "The dates hold again, and the plan is worth less than before." | tests/test_api.py:31 | `pytest -q`; in the container $202,915 before the notice and $121,138 with the contractor
- "Small random lists are also solved by trying every combination, and both answers must agree." | tests/test_plan.py:138 | `pytest -q`
- "A vendor that has not signed cannot get health records." | tests/test_plan.py:79 | `pytest -q`
- "An exact search compares all choices under the same limits: hours for each skill and month, the budget, fixed dates and what must come first." | tests/test_plan.py:138 | `pytest -q`, 25 random lists against every combination
- "When the fixed dates do not fit, the tool puts new requests on hold and shows what is still short, by skill and month." | tests/test_plan.py:96 | `pytest -q`
