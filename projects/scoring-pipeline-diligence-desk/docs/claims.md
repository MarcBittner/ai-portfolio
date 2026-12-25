# Claims

- "Code finds and ranks the risks; the model words the talking points." | src/sdesk/risk.py:36 | read register(); no model call outside advisor.py
- "The errors are the ones Python raises on this data, shown with the line that raised them." | src/sdesk/checks.py:12 | live run: TypeError line 20 and ZeroDivisionError line 21
- "For one creator and day, the first valid row is kept, so a later correction is ignored." | src/sdesk/pipeline.py:56 | read harden(): quarantined rows are not marked seen; first valid row wins
- "The hardened one scores 22 creators, leaves 2 stale ones unscored, and agrees with a clean feed at 0.892." | src/sdesk/pipeline.py:81 | live run with all boxes
- "The old job now finishes, with rank agreement 0.538. The hardened job reaches 0.998." | src/sdesk/review.py:20 | live run with unit drift only
- "F-1 is unit drift in one source, with 8 creators affected and a risk of 20." | src/sdesk/risk.py:36 | live run
- "all seven classes are found on each seed, with no false findings on clean feeds." | src/sdesk/evalrun.py:16 | ./run.sh eval gate: PASS

## Not run

None of the Try it steps were skipped: all five were run on the live address with Chromium. Setup, test (26 passed), eval gate and serve were run on this machine without a model.

## Pictures

Pending.

## Unsure

Nothing.
