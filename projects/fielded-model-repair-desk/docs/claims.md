# Claims

One line for each sentence of the README that could be too strong: the sentence, where the code does it, what was run.

- "Proof labels never teach." | src/repairdesk/sites.py:69 | `pytest tests/test_bench.py`: the two sets do not overlap in 1, 2, 3 or 4 rounds, and hiding the labels nobody bought changes no score
- "Press **Read another round** (160 labels) twice, and **Retrain with home data** passes." | src/repairdesk/sites.py:14 | 120 proof and 40 teaching labels a round; walked in a browser at 390 px, passes at round 3 with 360 proof labels
- "An error rate of 5% is shared over six repairs and four rounds." | src/repairdesk/sites.py:15 | simulated 40,000 plans of six unrelated repairs, each right 79.99% of the time against a floor of 80%: at least one passed in 2.7% of plans
- "The gate blocks a repair that loses more than two points (the default) on 800 home pictures, or a class proven to be found less than half the time." | tests/test_rules.py:60 | `pytest tests/test_rules.py`: 0 of 12 is blocked, 1 of 9 is not
