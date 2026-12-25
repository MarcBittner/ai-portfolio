# Claims

- "Code works out the alert from the log." | src/gate/domain.py:135 | Run it on never-started, will-miss, not-landed and staging-regression on the live demo; pytest 30 passed
- "The limits are fixed: 15 minutes to start, 20 minutes of silence, and typical stage times for the projection." | src/gate/domain.py:19 | read the constants
- "A model proposal has to match that answer." | src/gate/domain.py:200 | engine.check with value "18" and 18.4 and with evidence ["a1","a1"] was rejected
- "The wording of its summary sentence is not compared with the log, so it can be wrong." | src/gate/domain.py:216 | engine.check accepted the right fields with the summary "all is fine, nothing wrong, 999 minutes"
- "A rejected proposal gives way to the code's answer." | src/gate/engine.py:55 | live demo, Ask the model first: the reply cited events [1, 2], was rejected, and the deterministic proposal was shown
- "A reply whose evidence list holds objects instead of ids makes the request fail." | src/gate/domain.py:210 | engine.check with evidence [{}] raised TypeError
- "A quiet case does not reach the model." | src/gate/engine.py:40 | read the early return for a case with no alert
- "Past that, run ids repeat, so an approval can be recorded against a newer run." | src/gate/api.py:60 | second reader: after 200 runs two runs both got r201 and approving recorded the later case

## Not run

- The Run it commands were run on a copy of the folder, except `python -m gate.evaluate`, whose function ran through GET /api/eval on the live demo.
- Try it step 3 was run by opening the case and pressing Run it; step 4 and 5 were run on the live demo.

## Pictures

pending

## Unsure

