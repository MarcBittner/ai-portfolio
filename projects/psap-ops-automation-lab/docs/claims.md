# Claims

- "You see 18 unsafe actions, 52% agreement and 3.1 hours saved, and **Ship this automation** is disabled." | src/opslab/agent.py:80 | local app, built page
- "Unsafe actions drop to 0, agreement is 96% and 5.7 hours are saved." | src/opslab/agent.py:80 | local app, built page
- "Five kinds of work, ranked by hours of routine work a week" | src/opslab/data.py:8 | local app table
- "The gate decides before anything ships." | src/opslab/api.py:49 | pytest, local app
- "It needs no unsafe action, at least 90% agreement with what a person did, and the hours goal, after rounding to one decimal place." | src/opslab/agent.py:12 | local app checks
- "The limit: unsafe means three listed cases, and the caller sets the goal." | src/opslab/api.py:22 | read of unsafe_reason and Experiment
- "The server runs the test again on a ship request." | src/opslab/api.py:49 | pytest: unguarded ship returns 409
- "If it proposes a different action, the guarded rules win unless it hands the ticket to a person." | src/opslab/model.py:54 | pytest tests/test_api.py
- "A short list of words such as fixed or resolved is checked." | src/opslab/model.py:16 | pytest tests/test_api.py
- "Data: four weeks of tickets built from a fixed seed." | src/opslab/data.py:4 | read of the code

## Not run

- a real model call: no gateway here
- no hosted demo: the steps ran on the local app

## Pictures

- pending

## Unsure

- none
