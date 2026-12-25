# Claims

- "A critical finding cannot be approved." | src/iacreview/api.py:106 | local app: Try to approve anyway was refused
- "It takes the 95th percentile, the next growth step and 70% use per worker." | src/iacreview/capacity.py:7 | local app: 42/min gave 45 workers
- "The limit: the figures are generated and the step is fixed at three times." | src/iacreview/sim.py:188 | local app
- "Text inside a change is treated as data." | src/iacreview/guard.py:17 | local app: injected description flagged
- "It is dropped if too long, if it names an unknown hyphenated resource, or if approving words meet a block." | src/iacreview/narrate.py:40 | read of valid(), tests
- "Open the **Scorecard** tab to see the rules run over 27 generated changes, next to a simple rule." | src/iacreview/evaluate.py:1 | local app: Scorecard, 100% and 11%
- "9 change types with 3 variants each, run offline" | src/iacreview/sim.py:10 | python -m iacreview.evaluate: GATE PASS

## Not run

- a real model call: no gateway here
- no hosted demo: the steps ran on the local app

## Pictures

- pending

## Unsure

- none
