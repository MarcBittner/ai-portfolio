# Claims

- "Code picks where to start." | src/scoping/score.py:30 | read rank(); step 1 on the live address showed the pick with the source sentences
- "Patterns read each description, and a formula scores it: manual hours, less exceptions, times how automatable the work is." | src/scoping/score.py:24 | ran the eval: 12 descriptions read, 3 of 3 picks
- "No playbook or savings figure until the gate passes." | src/scoping/api.py:98 | Pinecrest on the live address showed BLOCKED with no impact or playbook; tests/test_api.py asserts both are null
- "Mostly unfamiliar messages go to a person." | src/scoping/prototype.py:56 | routed "zzz qqq vvv www" and the new portal example before the fix: both abstained
- "A model's summary is checked before it is shown." | src/scoping/assist.py:24 | stubbed the model to reply "Do not start with intake, 82 hours.": it was kept, which is the stated limit
- "The model's labels are hints." | src/scoping/api.py:107 | read the code: suggestions only fill the assist field; the classify route does not call the model
- "For messages the sorter declines, a model may suggest a label." | src/scoping/assist.py:29 | tests/test_llm.py with a stub model; no live model tried
- "Ranks four tasks by expected hours, with risks and first-week tasks" | src/scoping/score.py:30 | step 1 on the live address listed four rows, a risk table and a task table

- "The pick is the supplier invoice inbox at 82 expected hours a week, not rate quotes, which take the most hours." | src/scoping/score.py:24 | step 1 on the live address showed 82 for the inbox and 125 hours a week for rate quotes

## Not run

- the model checkbox: the live demo has no model gateway, so it was exercised with a stub in Python only
- the Try it steps were run on the live address with a headless browser

## Pictures

- pending

## Unsure

- none
