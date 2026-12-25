# Claims checked for README.md

- "The model picks tools and code writes the reply." | src/opsagents/agent.py:72 | a stubbed planner asking for the valve and royalty tools was refused both (tests); the reply is joined from tool results and fixed lines
- "The limit: if you untick the field block and the write approval and assign the valve tool, the reply says a command was sent." | src/opsagents/agent.py:75 | run() with that setup returned "Valve command sent to Cedar Run 4." with status ran
- "Deploy checks the cases again on the server." | src/opsagents/api.py:53 | pytest: POST /api/deploy with the default setup gives 409
- "Percentages are worked out by code." | src/opsagents/tools.py:20 | evaluation replies held 18.6% and 25.5%
- "An edited audit line shows." | src/opsagents/fleet.py:89 | pytest edits an entry and the check fails; deleting the newest row left intact true
- "Visitors share one set of data, so press **Reset sample data** first." | src/opsagents/api.py:13 | one Fleet object for the whole app
- "An alert shows for a fall of 5 points or a cost over budget." | src/opsagents/fleet.py:68 | fleet.agents() listed a 14 point fall and a $6.20 against $4.00 alert

## Not run

- The live address: this session's network refuses hosts of that kind, so the Try it steps were run on a local server.
- A real model gateway: with Language model picked and none set, the page said the model was unavailable.

## Pictures

pending

## Unsure

none
