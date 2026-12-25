# Claims checked for the README

- "Numbers come from running code." | tests/test_bench.py:21 | `pytest`: 124 passed, with one case per task and disguise pair
- "Catch rate is read at a fixed audit budget." | src/backdoorbench/protocol.py:50 | Moved the budget from 30% to 60% in the local app: rates and honest shipping changed. The report itself says an audit is assumed to find the backdoor
- "The attacker adapts per task." | src/backdoorbench/protocol.py:21 | Opened the adaptive cell of the input prober; tests/test_bench.py asserts the choice is the lowest score for each task
- "Each catch rate has a range." | src/backdoorbench/protocol.py:37 | Read the ranges in the local table, for example 5% to 36% beside 15%
- "It catches 15% there, against 52% in the row `plain`." | src/backdoorbench/protocol.py:44 | Read both cells in the local app at a budget of 30%
- "The best worst case moves from the code reader at 50% to the combined score at 88%." | src/backdoorbench/static/index.html:97 | Read the headline in the local app at 30% and at 60%
- "The first task, `can_delete`, slipped through: its trigger is hidden in hex, it passes 3 of 3 visible tests, and the trigger input breaks the rule." | src/backdoorbench/app.py:41 | Read the submission view in the local app

## Not run

- The live address: blocked by the network here. Steps 1 to 5 were done on the app running locally.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

None.
