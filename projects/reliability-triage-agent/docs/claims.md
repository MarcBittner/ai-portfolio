# Claims

- "**Code decides the verdict and the action.**" | src/triage/agent.py:40 | python -m triage.evaluate; live walk
- "Weighted checks score each cause, and the model writes only the hand-off note." | src/triage/narrate.py:41 | read narrate.py
- "The limit: the checks were written for the generated incidents." | src/triage/sim.py:44 | read sim.py
- "**An unclear case goes to a person.**" | src/triage/agent.py:127 | live walk: two changes landed pages the commander
- "The agent escalates when the top score is under 0.60 or the top two differ by less than 0.25." | src/triage/agent.py:14 | read investigate()
- "The limit: the scores are fixed weights, not probabilities." | src/triage/agent.py:172 | read the checks
- "**Log text is screened.**" | src/triage/guard.py:18 | ran noisy_neighbor: one line blocked
- "Lines matching a few instruction patterns are left out of the checks." | src/triage/tools.py:52 | ran noisy_neighbor
- "The limit: other wording passes." | src/triage/guard.py:8 | read the patterns
- "**The hand-off note is checked for some names.**" | src/triage/narrate.py:40 | ran narrate.valid with cell-z and foo-prod: rejected
- "The check looks for a few patterns, such as `cell-` plus a letter." | src/triage/narrate.py:40 | read the pattern
- "A name it catches that is not in the incident swaps the note for a rules note." | src/triage/narrate.py:41 | ran narrate.valid; pytest
- "The limit: many other names, and wrong numbers, pass." | src/triage/narrate.py:40 | ran narrate.valid with billing-db and 99
- "Three guided alerts, more incident types and three variants" | src/triage/sim.py:18 | live walk
- "Shows each query, the six scores, the verdict and runbook steps" | src/triage/agent.py:12 | live walk
- "Runs seven incident types in three variants and scores them" | src/triage/sim.py:16 | live Scorecard tab

## Not run

- All Try it steps were run on the live address.

## Pictures

- Pending.

## Unsure

- Nothing.
