# Claims

- "In Premium billing, escaped defects are "33% / 1%", agent first." | src/change_scorecard/data.py:28 | live demo step 1
- "Five sample replies are listed, and the faithful one is the one accepted." | src/change_scorecard/evalrun.py:42 | pytest test_only_the_faithful_reply_is_accepted; live demo step 3
- "It shows how often each planted call was found across 20 generated quarters." | src/change_scorecard/evalrun.py:17 | python -m change_scorecard.evalrun
- "An area is tightened when the 95% interval for its defect or rework gap is above zero." | src/change_scorecard/measure.py:92 | read measure()
- "An area needs 20 changes on each side." | src/change_scorecard/measure.py:7 | pytest test_too_few_changes_gives_no_call_and_no_intervals
- "Limit: larger samples can still mislead; across 20 quarters the eval made 3 false "tighten" calls." | src/change_scorecard/evalrun.py:17 | python -m change_scorecard.evalrun: 1 and 2 wrong calls
- "Limit: swapped figures, "forty percent" in words and a new sentence without digits pass the checks, as does a lower-case change id that reuses a known number." | src/change_scorecard/report.py:64 | report.validate returned no problems for both
- "Limit: a reply saying those areas are fine passes." | src/change_scorecard/report.py:68 | report.validate accepted "Premium billing and Admin Portal are both fine."
- "Standard library, 800 bootstrap resamples" | src/change_scorecard/measure.py:8 | read measure()

## Not run

The Try it steps were done on the live address with a browser; the tests, eval and server were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
