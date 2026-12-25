# Claims checked

- "A passing proposal has been run." | src/qtune/verify.py:67 | live demo, Tune it on the timeline case: before and after plans and work units shown; drops-filter button rejected
- "The rows must match in order, with decimals rounded to three places, and the old work divided by the new, rounded to one decimal, must be 2.0 or more." | src/qtune/verify.py:122 | live drops-filter button: "it returns different rows"; pytest 29 passed
- "A new index has to show in the plan." | src/qtune/verify.py:120 | live Ask the model first: a partial index was rejected with "the planner does not use the proposed index"
- "A rewritten query is also checked as text." | src/qtune/verify.py:54 | live injection button: "more than one statement"; offline evaluation 8/8
- "A model proposal that fails the checks is marked." | src/qtune/narrate.py:35 | live Ask the model first: model name and rejection reason shown
- "Pick one of five queries and tune it. When a fix passes, read the proof and approve or reject the migration" | src/qtune/cases.py:40 | live demo case list shows five
- "400 members, 40,000 habit events over 90 days and 6,000 coach messages" | src/qtune/db.py:30 | read in code

## Not run

- git clone, the venv line and pip install -e: the same dependencies were installed into a separate environment; pytest (29 passed) and the evaluation (8/8) were run from the project folder.
- uvicorn was not started locally for this project; the Try it steps were done on the live demo.

## Pictures

pending

## Unsure

- none
