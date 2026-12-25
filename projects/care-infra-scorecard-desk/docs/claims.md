# Claims in the README

- "A cause the rules contradict goes to you." | src/cisd/engine.py:44 | live page: I2 was left for a person
- "Code builds the plan." | src/cisd/engine.py:130 | read roadmap() and approve(): no model call
- "Grades, critical risks, funding and the approval gate are plain functions of the data, the chosen causes, the engineer-weeks and what you type." | src/cisd/engine.py:100 | live page: plan changed with the causes and the slider
- "An explanation gets a text check before it is marked accepted." | src/cisd/ai.py:28 | pytest test_memo_check; live R1 explanation accepted
- "The approval request is refused while something is open." | src/cisd/engine.py:154 | live page: refused for I2, I8 and the missing owner
- "An incident with no cause, an unfunded critical risk without a written reason, or funded work without an owner blocks it." | src/cisd/engine.py:154 | read approve(); pytest test_approval_gate
- "Networking and storage are red because their error budgets are spent." | src/cisd/engine.py:113 | live page: 103% and 128%
- "Drag Engineer-weeks available down to 10" | src/cisd/static/index.html:28 | live page: asked about D1 and D2
- "With I3 or I7 marked rollout, drag it to 40, and it asks you to name an owner for the delivery tooling work." | src/cisd/data.py:19 | live page at 40
- "Shows eight writeups, each with a list of causes" | src/cisd/data.py:30 | live page: 8 writeups
- "Amber when cost is over budget, a critical risk is open or at least 75% of the budget is used." | src/cisd/engine.py:115 | read scorecard()
- "Limits: model jobs are held in memory." | src/cisd/api.py:47 | read _spawn()
- "On-call flag: at least 25 pages, or at least 10 at night, in 30 days." | src/cisd/engine.py:85 | read oncall()
- "What cannot wait" | src/cisd/static/index.html:26 | heading on the live page, above the list of nine risks

## Not run

- The Run it commands were run in a copy of the project folder outside the repository, with a different port and no gateway.
- `docker build`: the README prints no Docker command.
- Step 5 on the live page stopped at the refusal; the approval with a YAML file was run in a local browser with no gateway.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
