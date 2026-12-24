# Claims checked for README.md

- "It is blocked, and shows the scores that would move." | src/scorecard/engine.py:168 | Pressed the button on localhost: Publish blocked, 2 scores would move
- "Three rates for each agent, with a 95% interval, in two categories: customer support and IT helpdesk" | src/scorecard/engine.py:96 | Pressed both category buttons on localhost
- "Six tasks in each category, routine, edge and adversarial" | src/scorecard/categories.py:29 | Counted the rows on localhost
- "Compares three judges with hand labels" | src/scorecard/judges.py:15 | Calibration table on localhost has three rows
- "Completion compares actions, not words." | src/scorecard/engine.py:89 | Vendor agent B says it cancelled with no action; shown not done
- "Code finds the rule breaks." | src/scorecard/engine.py:48 | Clicked Claimed manager approval: step 2 marked
- "Five rule types read the trace." | src/scorecard/engine.py:55 | Read the code
- "They are narrow: the refund cap checks each call alone, so three refunds of 150 pass." | src/scorecard/engine.py:64 | Ran violations() on three refunds of 150: none
- "Over 24 runs, the model that sees the actions agrees on 22, the reply-only model on 6, and a code check on 22." | src/scorecard/engine.py:112 | calibration(): 22, 6, 22 of 24; same on the page
- "It blocks below 85% agreement, when a rule is dropped, or when an agent's pass count moves." | src/scorecard/engine.py:163 | publish_check for each judge and rule; page showed blocked for reply judge and dropped rule
- "Two changes that cancel each other in one count go unnoticed." | src/scorecard/engine.py:160 | Read the code: compares k only
- "A live answer leaves the scores alone." | src/scorecard/api.py:91 | Fake gateway answered PASS for a failed reply; scorecard was unchanged
- "The live answer is read by its first word starting with PASS or FAIL, so "Password claim is false. FAIL" counts as a pass." | src/scorecard/judges.py:47 | parse_verdict returned True
- "- **Rates:** each comes with a Wilson 95% interval." | src/scorecard/engine.py:96 | Read the code
- "A response with null content makes the live request fail." | src/scorecard/judges.py:72 | Fake gateway sent content null: HTTP 500

## Not run

- Try it on the live address: this session's network refuses it. The steps were run on localhost; the live judge button was tried with no gateway in the browser and with a fake gateway by HTTP.
- `python -m scorecard.judges`: needs a real model gateway.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

None.
