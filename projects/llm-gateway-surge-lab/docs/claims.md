# Claims

- "The model suggests, the simulator judges." | src/gwlab/planner.py:69 | live page: model change judged with breaches 5 to 2
- "Some unsafe changes are blocked." | src/gwlab/planner.py:75 | live page: risky change refused on Approve
- "Turning fallback off, moving agent traffic to a weaker tier, or growing cost per answered token above 1.6 times blocks approval." | src/gwlab/planner.py:18 | live page: attempt with reserved_capacity 6 rejected for cost
- "A passing fix need not fix everything." | src/gwlab/planner.py:80 | live page: PASSED with 2 breaches remaining
- "On a fresh page you see 5 service targets broken and 40.43% of tokens rejected." | src/gwlab/sim.py:119 | live page printed 5 and 40.43%
- "Six invented suppliers and 50 models in three tiers, each with a price, a delay and a tokens per minute limit." | src/gwlab/catalog.py:1 | live page header
- "The offline scenario reader misses one of its six cases." | src/gwlab/evaluate.py:1 | python -m gwlab.evaluate: 5/6

## Not run
No model gateway was run locally. The Try it steps were pressed on the live address with headless Chromium.

## Pictures
pending

## Unsure
None.
