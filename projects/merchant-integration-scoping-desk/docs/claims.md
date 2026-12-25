# Claims checked

- "Rules read the email first." | src/mis/analyze.py:8 | local app step 1: "rules read every field: no model needed"
- "Findings and days come from code." | src/mis/events.py:27 | local app steps 2 and 3: findings and plan days
- "The brief is checked for new numbers." | src/mis/llm.py:87 | read in code; pytest 19 passed
- "The replay is clean and the plan is 3.5 working days." | src/mis/scope.py:33 | local app step 1: "3.5 working days of work"
- "Input: an email of 10 to 1,500 characters and at most 200 events." | src/mis/api.py:17 | read in code

## Not run

- git clone, the venv line and pip install -e: the same dependencies were installed into a separate environment. The app was run with uvicorn from the project folder and the Try it steps were done there.
- No model gateway was set, so the model path was not run.
- There is no live demo: listed as taken down in scripts/not-live-demos.txt.

## Pictures

pending

## Unsure

- none
