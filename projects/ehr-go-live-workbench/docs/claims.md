# Claims checked for this README

Run locally on port 8101 with `uvicorn golive.api:app`, using the page in Chromium (Playwright) and direct HTTP calls.

## Claims

- "The server decides whether the gate is open." | src/golive/api.py:165 | POST golive on a fresh session returned 409 "gate is closed: 2 blocking check(s) failing"
- "A go-live request gets status 409 while a blocking check fails, so the greyed button is not the one guard." | src/golive/api.py:172 | same call, without the page
- "The limit: the checks cover this feed and these calls, not every setting." | src/golive/ops.py:146 | saved prior_auth_types without EGD45: gate ready; saved a type map sending GI-EGD to FUP20: gate ready and golive 200
- "Drop upper endoscopy from the approval list and the Lakeshore gate can still open." | src/golive/ops.py:172 | interface_tz America/Chicago with prior_auth_types ["COL60"]: gate ready, no failing checks
- "Ticket status is worked out from the current settings." | src/golive/ops.py:136 | applied both fixes, both resolved; reset, both open again
- "Setting Lakeshore to New York time leaves the time ticket open." | src/golive/ops.py:82 | saved America/New_York for Lakeshore: LKS-1 stayed open, G2 and G6 failed
- "The limit: the nurse line ticket only checks that the field is not blank." | src/golive/ops.py:117 | saved escalation_clinical "x" for Harbor: HSS-2 closed and, with ZPD, golive returned 200
- "Code decides what the agent does." | src/golive/agent.py:146 | ran the six calls in the page; read every flow, none branches on the matched intent
- "A small word matcher labels the caller's intent, and that label is only displayed." | src/golive/agent.py:29 | the label appears in the understand() tool line only
- "A message you send shows the stages it reached, the time each took and the reply sent back." | src/golive/pipeline.py:143 | deleted SCH-2 and pressed Send to the interface: four stages with times and ACK AE; sent "hello": ACK AR
- "The limit: a timestamp with a year before 1000 can crash the request." | src/golive/pipeline.py:173 | sent an S12 with start 000101010000: HTTP 500, ValueError in the log
- "A message you send over 20,000 characters is refused with status 413." | src/golive/api.py:110 | tests/test_core.py posts 30000 characters and gets 413
- "Two of the six calls fail: one reads back the wrong hour, one books a colonoscopy without asking the insurer for approval." | src/golive/agent.py:226 | opened Rehearse: S2 wrong_readback, S6 booked_without_pa
- "Run the self-test shows 8 of 8 passed." | src/golive/selftest.py:90 | pressed Run the self-test: 8 of 8 passed
- "A project you take live is shown as 8 days, a fixed number and not a measurement." | src/golive/api.py:177 | took Lakeshore live, opened Field patterns: 8 d
- "State: kept for up to 500 ids, least recently used dropped first." | src/golive/ops.py:195 | read the code; not filled past 500
- "Self-test: eight cases, including 300 damaged messages and the spring clock change." | src/golive/selftest.py:90 | GET /api/selftest returned 8 cases, all passed
- "A message leaves a trace." | src/golive/pipeline.py:136 | sent an edited message and read the stages shown

## Not run

- The live address: this session's network refuses the host. The Try it steps were done on the local app instead.
- `cd projects/ehr-go-live-workbench` and the install, test and server lines were run in a copy of the folder with a fresh environment (17 tests passed, /health answered). The server ran on port 8111 there, not 8080.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- Whether the deployed copy matches this code.
