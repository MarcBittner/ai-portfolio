# Claims checked

- "Rules decide the cause and the ready mark." | src/meshdebug/diagnose.py:89 | live demo steps 1 to 4; build() takes no model output; pytest 22 passed
- "A model message is checked before it is shown." | src/meshdebug/llm.py:79 | pytest 22 passed (model replies stubbed)
- "A model theory stays a suggestion." | src/meshdebug/llm.py:97 | read in code and static/index.html:112
- "A handoff needs a second version to compare." | src/meshdebug/artifacts.py:192 | live demo steps 3 and 4: blocked, then ready
- "A firewall change is marked READY after six checks." | src/meshdebug/artifacts.py:44 | live demo step 1: "READY 6 checks"
- "All three customers, their machines and their logs are invented." | src/meshdebug/data.py:1 | module docstring
- "Three or more goroutine counts from one machine, on lines with a timestamp ending in Z, that never fall, in the order of the lines, and end at five times the first or more." | src/meshdebug/diagnose.py:71 | read in code; eval steady-count trap

## Not run

- git clone as printed. ./run.sh test (22 passed), eval and serve ran in a copy of the folder, set up with uv.

## Pictures

pending

## Unsure

- none
