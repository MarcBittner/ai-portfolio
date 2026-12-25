# Claims checked for this README

- "Code decides, the model phrases." | src/triagedesk/api.py:41 | read api.py: each route computes the result before draft is called, and draft returns text only
- "Drafts get a basic number and ticket id check." | src/triagedesk/rubric.py:144 | pytest: a reply containing 4242 is rejected; a second reader got decimals and lower-case ids through, stated as the limit
- "A draft with a new run of digits, or a new id written like SEC-104, is rejected." | src/triagedesk/api.py:56 | read draft, numbers_ok and ids_ok
- "The label says who wrote it." | src/triagedesk/api.py:60 | live demo: rationale and rollup showed the model tier and name
- "The desk works without a model." | src/triagedesk/api.py:47 | pytest test_gate_message_falls_back_without_gateway; live demo code-only buttons
- "Tiers: Critical from 85, High from 60, Medium from 35, Low below." | src/triagedesk/rubric.py:8 | read TIERS
- "each scored up to 3, weighted 3, 2, 2, 2 and 1, then scaled to 100" | src/triagedesk/rubric.py:7 | live demo showed the five scores and weights

## Not run

- A model reply in a wrong format: read in code only, src/triagedesk/gateway.py, not tried.
- Docker image: not built on purpose.

## Pictures

Pending, added by script.

## Unsure

None.
