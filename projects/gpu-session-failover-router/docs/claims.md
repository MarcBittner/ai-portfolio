# Claims checked for README.md

- "With rules answering and default settings, 16 of 30 people keep their call and 14 hang up." | src/session_router/router.py:69 | Pressed Diagnose on localhost; page showed 16 of 30 keep their call, 14 hang up
- "All 30 hang up." | src/session_router/router.py:57 | Set the slider to 0 on localhost; page showed 0 of 30 keep their call, 30 hang up
- "Drag it to 8 and all 30 keep their call, with standby cards costing $140.80 an hour." | src/session_router/router.py:47 | Set the slider to 8 on localhost; page showed 30 of 30 and $140.80/hour
- "A drain needs the metrics to agree." | src/session_router/router.py:14 | Pressed the planted-log button and sent a fake model reply naming a healthy pool; gate refused both
- "Code allows it when that pool's 95th percentile frame time is over 60 ms or its error rate is over 5%." | src/session_router/router.py:10 | Read the code (40 ms budget times 1.5); healthy pool at 17 ms was refused
- "The model's pool name is checked." | src/session_router/llm.py:41 | Fake gateway replied with pool omega; rules answered and the page source said the reply was rejected
- "Unless the gateway marks itself offline, a response with null content or an empty choices list makes the request fail instead." | src/session_router/llm.py:63 | Fake gateway sent content null and an empty choices list; both answered 500
- "The move table is computed by code." | src/session_router/router.py:28 | Fake gateway sent a reason claiming 900 people moved; the reason was shown, the plan code takes only the pool name
- "EU callers are moved to EU pools and US callers to US pools." | src/session_router/router.py:43 | Ran plan() for every standby, weight and per-GPU setting on both failures; no EU caller left the EU zone
- "An approval needs an allowed move and a name." | src/session_router/api.py:94 | POSTed approvals with drain none and a healthy pool (409), and pressed Approve with an empty name (refused)
- "The server refuses it otherwise." | src/session_router/api.py:97 | Same POSTs as above
- "- **Privacy:** the approval list is shared by all visitors and holds up to 50 lines, so a typed name is visible to the next person who approves." | src/session_router/api.py:102 | Read the code: one deque for the process; approve returns the whole list
- "for each group of callers, standby slots in their own zone within a 110 ms network round trip are filled before cold GPUs there." | src/session_router/router.py:47 | Read placement loop; no move in any setting had a round trip over 110 ms
- "A call frozen for more than 15 seconds counts as lost." | src/session_router/fleet.py:8 | Read the code; 130.2 s freezes were counted as hang-ups
- "The offline eval has 14 cases for the gate and parser." | src/session_router/evaluate.py:11 | python -m session_router.evaluate: rows add to 14, PASS
- "The reason is cut to 200 characters and its content is not checked." | src/session_router/llm.py:43 | Second reader sent a 300-character reason; 200 came back

## Not run

- Try it on the live address: this session's network refuses it. The same steps were run against the app on localhost with no model gateway, so the model-answered path was tried only with a fake gateway.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

None.
