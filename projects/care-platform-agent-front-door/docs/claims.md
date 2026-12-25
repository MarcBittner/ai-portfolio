# Claims checked for the README

- "Tool grants are checked in code." | src/front_door/tools.py:49 | in the page, pressed the coding agent medication button: "blocked: tool grant"; POST /api/run with a stand-in model that asked for get_ci_run on the same request was refused too
- "The data class is read again after the tools answer." | src/front_door/runtime.py:130 | pressed Missed care reminder: planning row showed resident_pii, answer row showed phi; classify('The resident has high blood sugar') returned internal
- "With the in-house lane down, a run that fetched diagnoses or medication stops before the answer call." | src/front_door/runtime.py:132 | took in-house down and ran the reminder with a logging stand-in model: one call (planning, frontier lane), outcome blocked: no lane
- "A routing change is tested before it ships." | src/front_door/evaluate.py:69 | POST /api/gate for the three proposals: two blocked with failed cases, one passed; python -m front_door.evaluate passed on the live rules
- "A model answer is checked for digits it was not given." | src/front_door/runtime.py:138 | stand-in model answered 12345 (discarded, rule answer shown) and "twelve times" (kept)
- "Some bad addresses and some badly shaped replies make the run fail with a server error." | src/front_door/llm.py:47 | stand-in model returned {"choices":[]}: POST /api/run answered 500
- "State: lost on restart, 500 sessions at most." | src/front_door/api.py:29 | read the trim loop
- "Limit: "twelve" passes, so does "60,600" when 60 and 600 were given, and so does a wrong sentence that reuses the right numbers." | src/front_door/runtime.py:36 | grounded("It waited 60,600 seconds.", "60 to 600") returned no invented numbers

## Not run

- The Try it steps on a live address: the project is listed as taken down and no address answers. All five steps were run against a local server.
- `./run.sh serve` on port 8061: the server was started with the same uvicorn command without --reload. `setup`, `test` and `eval` were run.

## Pictures

pending

## Unsure

nothing
