# Claims

- "A model's plan is graded by the simulator." | src/devicefleet/api.py:93 | tests/test_api.py test_model_plan_is_graded_by_the_simulator passed; a weak plan from a stand-in gateway failed in the simulator
- "A line with no finding tag, or an unknown one, rejects the memo, and the code memo is shown." | src/devicefleet/capacity.py:151 | verify_memo on launch findings: unknown id, no id, 3x and 1,000 rejected; "ninety", "-8", "v99" passed
- "A model memo is checked against the findings." | src/devicefleet/capacity.py:139 | same calls
- "Two methods size the fleet." | src/devicefleet/capacity.py:52 | ./run.sh eval: six rows, gaps of 0 or 1
- "In the six rows shown, steady and doubled load, the simulator needs the same number or one more." | src/devicefleet/capacity.py:52 | ./run.sh eval printed 5/6, 6/6, 13/13, 9/10, 10/11, 22/23
- "The page works without a model." | src/devicefleet/api.py:102 | served with no LLM_GATEWAY_URL; Propose a plan and Write the memo both answered from code
- "In the plan fields, set ios hosts to 16, android hosts to 20 and build hosts to 40, then press Run load test." | tests/test_api.py:17 | done in Chromium on the local server; every pool met the target
- "Every pool meets the target, and the fleet cost reads $73.6 an hour." | src/devicefleet/sim.py:218 | same run; page showed $73.6/h
- "At 25% two pools are marked "late"." | src/devicefleet/capacity.py:104 | Capacity model tab at 25: Mac build and iOS rows showed late

## Not run

- Live address: none. scripts/not-live-demos.txt says this demo was taken down, and both address forms answered 404.
- Run with a real model gateway: none was available. Stand-in replies only, through the tests.
- Dockerfile: not built.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
