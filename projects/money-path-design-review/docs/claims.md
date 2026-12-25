# Claims checked for the README

- "Code decides, the model only words it." | src/mpdr/engine.py:213 | pytest; local run with no gateway gave scores and verdict
- "A gate beats the weights." | src/mpdr/engine.py:160 | local page: scalability 5, others 0: sharded stays third
- "A model reply is screened for new numbers." | src/mpdr/llm.py:50 | read grounded(); pytest
- "It runs without a model." | src/mpdr/llm.py:68 | local Phrase the rationale: offline label and facts line
- "The sharded one stays below both eligible options." | src/mpdr/engine.py:160 | local page
- "The verdict is reject: 150 transactions a second is below the target of 300, and a retry can post twice." | src/mpdr/engine.py:213 | local page, claims payout, batch-rerun
- "a week counts as 5 working days" | src/mpdr/engine.py:201 | local page: 8 weeks shows 40 days available

## Not run
- Live demo: there is none (both likely addresses answer "no such demo").
- A model rationale: no gateway here.

## Pictures
- none: there is no live demo to take them from.

## Unsure
- none
