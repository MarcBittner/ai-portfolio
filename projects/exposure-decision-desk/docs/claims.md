# Claims

- "Proof can outrank severity." | src/exposuredesk/engine.py:82 | GET /api/exposures: F04 (severity 5.3, proven) fix_now, F02 (9.8, blocked) accept
- "A proven finding with a route to a critical system is marked Fix now, so a 5.3 sits above a 9.8 that was blocked." | src/exposuredesk/engine.py:82 | GET /api/exposures: F04 third in the list, F02 last
- "The limit: a proven finding with no such route is ranked by score." | src/exposuredesk/engine.py:82 | read score()
- "Code decides the verdict." | src/exposuredesk/api.py:68 | read memo(): the reply changes the text shown, not the verdict
- "On the F01 finding, a draft with the figure 500, the id F99 or a listed word such as "mitigated" is rejected." | src/exposuredesk/engine.py:160 | tests/test_core.py draft cases for 500 and "mitigated"; second reader: F99 rejected
- "The limit: "100,100", "F100" or a figure written in words can pass." | src/exposuredesk/engine.py:154 | second reader: "100,100" and "F100" passed; check_draft "We could lose ninety million dollars." returned None
- "Approving under your own name is refused." | src/exposuredesk/api.py:124 | Try self-approval was refused; test_risk_acceptance_gate with " analyst "
- "A proven finding cannot be proposed." | src/exposuredesk/api.py:106 | Propose acceptance on F01 was refused
- "The limit: there is no sign-in, so one person can type two names, even a blank one." | src/exposuredesk/api.py:38 | second reader: an approver of two spaces was accepted
- "A repeated record is ignored." | src/exposuredesk/engine.py:29 | page showed 35 received, 32 applied, 3 redeliveries ignored
- "The limit: a corrected row with the same key is dropped too." | src/exposuredesk/engine.py:29 | read ingest(): INSERT OR IGNORE
- "A malformed address or reply can make the request fail." | src/exposuredesk/gateway.py:29 | second reader: an address without a scheme gave a 500

## Not run

- No live address is listed for this app in scripts/live-urls.json or catalog.json, so Try it was done on a local run in Chromium.
- The Dockerfile was not built. No real model gateway was run.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
