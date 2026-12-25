# Claims

- "Its alert shows dissolved oxygen low from hour 90, with the stirrer speed beside each reading." | src/rundesk/detect.py:40 | live page: rows BR-2041-090 to 094 with agitation
- "The text is marked as written by the model, or by rules, with the reason if a model answer was rejected." | src/rundesk/static/index.html:97 | live page: written by the model, passed all checks
- "A numbered record appears with the approver's name and source rows." | src/rundesk/api.py:90 | live page: DEV-001 opened by process scientist
- "The one about antibody titer is turned down." | src/rundesk/agent.py:109 | live page and local call: refused
- "| Ask the run history | Searches the alerts of fourteen runs |" | src/rundesk/feeds.py:15 | nine history and five live runs
- "**Rules raise alerts.**" | src/rundesk/detect.py:54 | read detect(): no model call
- "Fixed limits and a stuck-reading rule decide, with no model." | src/rundesk/detect.py:54 | read detect()
- "The limit: the limits are the same for every run and hour, which a real process would not use." | src/rundesk/detect.py:6 | read LIMITS
- "It is replaced if it lists a row it was not shown, cites no row or returns another cause key." | src/rundesk/agent.py:41 | ./run.sh eval: the rejection cases pass
- "The limit: the words are not compared with the cause, and some false figures pass, such as one spelled out." | src/rundesk/agent.py:53 | check() with "ninety percent" accepted; only the cause key is compared
- "The model can only agree with them." | src/rundesk/agent.py:101 | read ask_history: model filter used only when equal to the keyword filter
- "The limit: the matching is on letter groups, so a question about a growth phase can be read as a pH search." | src/rundesk/agent.py:81 | asked "What happened in the growth phase?": filter ph low
- "The limit: some oddly shaped replies, such as a list where one word belongs, fail the request." | src/rundesk/agent.py:93 | stubbed reply with signal ["do"]: TypeError
- "The approver name is not sent." | src/rundesk/api.py:77 | read open_record: no model call
- "Eight identical temperature, pH or oxygen readings in a row count as stuck." | src/rundesk/detect.py:60 | read detect()
- "The name is not verified." | src/rundesk/api.py:28 | read Approval and open_record
- "40 test runs for each of four faults and for clean runs, plus five checks on the answer guard." | src/rundesk/evaluate.py:11 | ./run.sh eval and the live page: gate pass

## Not run

- A rejected model answer on the live page: the one tried passed.

## Pictures

- docs/main.webp and docs/after.webp: pending, added later by script.

## Unsure

- None.
