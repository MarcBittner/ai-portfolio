# Claims checked for the README

- "The baseline is computed from pull requests." | src/gate/domain.py:53 | read measure(); test_measures_come_from_pull_requests passed
- "Coding time is not named as the bottleneck." | src/gate/domain.py:55 | read measure(): coding is left out of the ranking
- "A target must be large but believable." | src/gate/domain.py:127 | pressed the bad proposals live; a cycle time plus deploys pair for the review team was accepted
- "The same checks judge the model." | src/gate/engine.py:56 | a reply with null content returned HTTP 500
- "Code takes medians and weekly counts over six weeks." | src/gate/domain.py:15 | read measure()
- "It must be at least 1.2 times the next, with at least 20 pull requests." | src/gate/domain.py:56 | new team and even-waits cases abstained live
- "**Eval:** 5 teams and 5 bad proposals." | src/gate/evaluate.py:12 | python -m gate.evaluate: 10/10
- "The app shows the latest 50 decisions." | src/gate/api.py:108 | read audit()
- "**Known fault:** after 200 runs, new runs share one id, so a decision can land on another visitor's run." | src/gate/api.py:72 | posted 205 runs: the last id was r201
- "Adopting targets changes nothing outside the app." | src/gate/api.py:88 | read decide(): it appends to a list in memory

## Not run

Nothing.

## Pictures

Pending.

## Unsure

None.
