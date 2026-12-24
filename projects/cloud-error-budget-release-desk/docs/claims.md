# Claims

Local app: `uvicorn gate.api:app --port 8102`, walked with Playwright. Model replies came from the stand-in server in tests/gw.py.

- "Code recomputes the figures." | src/gate/domain.py:56 | Page showed the four checks for three cases.
- "A proposal is rejected unless its budget seconds, consumed seconds, remaining percent and action equal what code computes." | src/gate/domain.py:81 | Pressed all five bad proposals: each rejected.
- "Other fields in the reply are not checked." | src/gate/domain.py:81 | engine.run with an extra "note" field: accepted as the model proposal.
- "Planned maintenance is left out." | src/gate/domain.py:52 | Document API run showed 2700 s consumed, the 30 minute upgrade excluded.
- "Only incidents marked unplanned count toward consumed time." | src/gate/domain.py:52 | Same run.
- "It is asked for four values." | src/gate/domain.py:67 | Read the prompt.
- "No unplanned downtime means no model call." | src/gate/engine.py:40 | Only maintenance showed "No change proposed"; engine.run returns before the model branch.
- "The one such case is Only maintenance; a month with a short outage still goes to the model." | src/gate/domain.py:53 | Ran the four cases; read deterministic().
- "A bad reply falls back." | src/gate/engine.py:62 | Stand-in replied "nope": deterministic answer shown. No server set: same.
- "A missing server, a reply without a JSON object or a wrong figure leaves the computed answer on screen with the reason." | src/gate/engine.py:58 | As above, plus the tests in tests/test_engine.py.
- "Some malformed replies, such as a null content field, can fail the request." | src/gate/engine.py:19 | Stand-in replied content null: engine.run raised TypeError.
- "Shared state:" | src/gate/api.py:19 | Read the code.
- "the audit list is held in memory and seen by all visitors." | src/gate/api.py:117 | Read the code.
- "After that, new runs reuse the same id, so approve soon after running." | src/gate/api.py:64 | 203 runs through TestClient gave ids r200, r201, r201, r201.

## Not run
- The live address: this session's network refuses it, so no step was tried there.
- A real model server: none was available.

## Pictures
Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure
- That the live address is up.
