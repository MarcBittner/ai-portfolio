# Claims

- "A critical finding cannot be approved." | src/iacreview/api.py:106 | local app: Try to approve anyway was refused
- "Text inside a change is treated as data." | src/iacreview/guard.py:17 | local app: injected description flagged
- "Open the **Scorecard** tab to see the rules run over 27 generated changes, next to a simple rule." | src/iacreview/evaluate.py:1 | local app: Scorecard, 100% and 11%
- "9 change types with 3 variants each, run offline" | src/iacreview/sim.py:10 | python -m iacreview.evaluate: GATE PASS

- "One check compares the autoscaler limit with a high percentile of intake, three times growth and 70% use per worker." | src/iacreview/capacity.py:12 | local app: 42/min gave 45 workers
- "It is dropped if approving words such as lgtm meet a block, among other text checks." | src/iacreview/narrate.py:43 | read of valid()

## Not run

- a real model call: no gateway here
- no hosted demo: the steps ran on the local app

## Pictures

- pending

## Unsure

- none
