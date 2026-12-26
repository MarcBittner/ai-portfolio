# Computed statements in the README, and what was run for them

- "The time until barnacles can settle there drops from 2.4 to 1.4 days." | tests/test_api.py:65 | `pytest -q`
- "Another ship, Borealis, now gets a high dose at Santos and pays for it with less at Durban and Tema." | tests/test_api.py:66 | `pytest -q`
- "A sensor says 97% at Singapore, where 25 to 76% was likely." | tests/test_api.py:68 | `pytest -q`
- "The page says what believing it would have cost: $18,681." | tests/test_api.py:69 | `pytest -q`: the plan made with the false reading, priced with the forecast without it
