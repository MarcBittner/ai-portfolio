# Claims

- "Code decides the verdict." | src/rird/engine.py:26 | read analyse(); /api/incident returns it before any draft call
- "Closed is not fixed." | src/rird/engine.py:18 | status_at: closed_on without verified_on gives closed-unverified; analyse counts it as bad
- "An action item counts as fixed once it has a verification date." | src/rird/engine.py:19 | read status_at
- "A short list of phrases such as \"human error\" is rejected, and so is a run of digits that appears nowhere in the facts." | src/rird/draft.py:66 | draft.verify: 300 days rejected; "21 days" accepted because 21 is inside 211; "The engineer forgot" accepted
- "For each cause of an incident, take earlier incidents with the same cause and the action items filed under that cause, with their status on the incident's date." | src/rird/engine.py:29 | replay 13 of 13 in Check the checks
- "A sentence can pass while saying the opposite of what it should." | src/rird/engine.py:109 | lint_action("Platform will not test anything, within 3 days, checked by nobody") passed
- "Pages per engineer in 30 days, with a flag for heavy load" | src/rird/engine.py:90 | read oncall() and the On-call load text
- "25 or more pages, or 10 or more after-hours pages, in 30 days." | src/rird/engine.py:94 | read the flag rule
- "Needs Python 3.11 or newer. Run from this folder. The app is then on port 8000." | pyproject.toml:12 | ran the block in a copy of the folder; uvicorn default port is 8000, /health answered
- "With no earlier incident it is new." | src/rird/engine.py:41 | N4 is new on the live app

## Not run

- Every Try it step and every command was run.

## Pictures

- pending

## Unsure

- None.
