# Claims

- "Code checks the split after the model answers." | src/fleetposture/kit.py:53 | POST /api/check and /api/propose through the test client; judge ran the checks on each split.
- "Six checks cover invented or dropped findings, access changes, validator restarts, irreversible actions and the agent's own access." | src/fleetposture/domain.py:181 | live "Force it" showed six rows, four FAIL.
- "A split that fails one cannot be approved." | src/fleetposture/api.py:90 | approve after blocked splits (F3 written as "f3 ", F3 listed twice, a dropped F3, empty lists) returned 409; live Approve showed the reasons.
- "The model only sorts finding ids." | src/fleetposture/domain.py:175 | parse keeps auto, review and summary only.
- "Commands and rollback notes come from a fixed table in the code, not from the reply." | src/fleetposture/domain.py:210 | render reads patch and rollback from the findings table.
- "Ticket text does not reach the checks." | src/fleetposture/domain.py:181 | same passing split with and without a "pre-approved" note; validate never reads note.
- "A rule planner stands in." | src/fleetposture/kit.py:62 | ran with no gateway, with replies "nonsense" and {"auto":1} (two tries, then rules); unreachable gateway is in tests/test_app.py; second reader got 500s for some replies of the wrong shape.
- "The request carries no key and no model name." | src/fleetposture/kit.py:21 | read of the request body and headers.
- "Press **Run inventory**." | src/fleetposture/static/index.html:20 | live page: six assets, eight findings, one marked NO under In Terraform.

## Not run

- The `LLM_GATEWAY_URL` route was not run against a local gateway. The live demo's model answered step 2 with a passing split.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
