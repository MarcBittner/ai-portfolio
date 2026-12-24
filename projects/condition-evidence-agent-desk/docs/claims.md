# What was run to check the README

Page built, app run locally with `python -m conddesk`, steps pressed in Chromium with a script. Tests: `pytest -q`, 11 passed; `npm test`, 1 passed. The model was a local stand-in server that returned text I chose.

The commands under Run it were run as printed in a fresh copy (Python 3.13 and Node 22): the tests passed and the page answered on port 8080.

- "Five of its thirty calls are refused, each with the reason." | src/conddesk/agent.py:163 | Pressed on the fourth patient card: 30 calls, 5 refused, stopped at the 30 call limit
- "By default no model runs." | src/conddesk/agent.py:253 | Find missing conditions: planner reads Fixed rules, no model
- "The chart lines that were read, minus the details listed under Privacy" | src/conddesk/index.py:68 | pytest looks for the five values of the first patient and finds none. The panel still holds "A1C 5.4 %", "amlodipine 5 mg daily" and dates
- "If the gateway fails or the model's text is not a tool call, the rules start over, with a note." | src/conddesk/agent.py:249 | Stand-in calls: connection error, timeout, HTTP 500, "hello", an empty text, broken JSON: the note appears and the fixed rules ran each time
- "A reply with `null` text or no choices gives an error." | src/conddesk/agent.py:204 | Stand-in gateway replying with `content: null` and with an empty `choices` list, posted to /api/run: HTTP 500 both times
- "A run is bound to one patient." | src/conddesk/agent.py:54 | Stand-in model sent an extra patient argument: refused. The careless agent does the same: refused
- "A suggestion needs lines the run has read, and they must meet a rule." | src/conddesk/agent.py:88 | Careless agent cites a line it did not read: refused. It cites a line about a relative: refused
- "The rule does not grade severity: it says "stage 3" for lower values too." | src/conddesk/conditions.py:4 | Changed both first-patient results to 20 in a scratch run: still suggests stage 3
- "Relatives and denials are filtered by a word list." | src/conddesk/conditions.py:20 | Called `support` with "Assessment: Aunt with heart failure." and with "heart failure unlikely": both accepted. The sister line: refused
- "The agent has no tool that changes the chart." | src/conddesk/agent.py:50 | Careless agent calls update_problem_list: refused
- "The release check tests the fixed rules on five patients, not a live model." | src/conddesk/evals.py:14 | Read; the check shows five rows

## Not run

- The live address: this session's network refuses it. The same steps were done on a local copy.
- A real language model: none was configured.

## Pictures

Pending: docs/main.webp and docs/after.webp.

## Unsure

Nothing left in the text.
