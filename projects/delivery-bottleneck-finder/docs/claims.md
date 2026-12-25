# Claims checked for the README

- "A proposal must match the rule's numbers." | src/gate/domain.py:97 | pressed the bad proposals live; all rejected
- "Coding time is not named as the stage to fix." | src/gate/domain.py:56 | read _truth_team: coding is left out of the ranking
- "A close call gets no answer." | src/gate/domain.py:58 | pressed No single bottleneck live
- "A model proposal goes through the same checks." | src/gate/engine.py:55 | live model proposal was rejected by them; a reply with null content returned HTTP 500
- "If a team's two largest waiting shares, rounded down, differ by less than 5, no plan is made." | src/gate/domain.py:58 | read truth(): one None returns None for the case
- "The target is 60 percent of the stage hours, rounded down." | src/gate/domain.py:61 | 41h gave 24h live
- "**Eval:** 4 cases and 5 bad proposals." | src/gate/evaluate.py:12 | python -m gate.evaluate: 9/9
- "**Known fault:** after 200 runs, new runs share one id, so a decision can land on another visitor's run." | src/gate/api.py:72 | posted 204 runs: the last id was r201
- "Committing targets is simulated." | src/gate/api.py:104 | read decide(): it appends to a list in memory

## Not run

Nothing.

## Pictures

Pending.

## Unsure

None.
