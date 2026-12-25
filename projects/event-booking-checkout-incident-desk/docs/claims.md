# Claims checked for README.md

- "Tested with Node 22.24; `package.json` asks for 22.13 or newer." | package.json:4 | npm test on Node 22.24.0 passed
- "A cause is accepted only when the booking data supports it." | src/analysis.ts:36 | Find root cause on both incidents: one Holds, five Rejected
- "It must cover at least 90% of failures, and its own rounded fail rate must be 90% or more." | src/analysis.ts:36 | read; node:test cause cases passed
- "The choice is among six written causes, so a cause outside that list is not found." | src/analysis.ts:13 | read the list of hypotheses; table showed six rows
- "The page offers the fix after a test run." | web/main.tsx:99 | Playwright: button disabled before Run the test
- "This lock is in the page: the server does not require the test." | src/app.ts:52 | curl POST fix rollback with no test run: 200
- "With the box ticked, recovery asks the first provider before charging again." | src/platform.ts:149 | provider incident, ticked: Charged twice 0; unticked: 80
- "A model-written update is screened before it is shown." | src/note.ts:22 | draftNote with stub replies
- "A model-written update is screened before it is shown." | src/note.ts:23 | stub with an extra 50% gave template; stub with no stuck count gave template
- "Money amounts are not checked." | src/note.ts:24 | stubs with $9,999,999 and with 99 percent were shown as model text
- "The page opens on **A new checkout release**: an alert, 60 stuck bookings and the money they are worth." | src/platform.ts:16 | live address and local run showed 60 stuck
- "Untick **Check the old provider before retrying** and press **Recover stuck bookings**: 80 bookings are charged twice." | src/platform.ts:149 | live address and local run showed Charged twice 80
- "Tests: 7 tests cover the pricing bug, causes, safe and blind retry, the replay, the model check and the HTTP flow." | test/platform.test.ts:9 | npm test: 7 pass

## Not run

- `LLM_GATEWAY_URL` with a real model: tried with a stub reply function only.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

Deleted after the third second-reader round: the fail-rate limit on other bookings, the percent-sign detail, the request log and the per-visit bookings.
