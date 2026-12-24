# Claims

Each quoted sentence is in the README, with the code behind it and what was run against a local copy.

- "A retried payment is charged once." | src/simulators.ts:25 | `npm test` against a local PostgreSQL, 12 tests passed; approved with the reply lost: one charge
- "Retries of a renewal carry the same key, and the finance side stores one charge per key." | src/integrations.ts:33 | approved with the reply lost: the second attempt was answered as already charged
- "It holds only with the fixed handler and a finance system that honors the key: with the old handler the demo charges twice." | src/integrations.ts:33 | approved with the old handler: two charges
- "A double click starts one payment." | src/app.ts:95 | `npm test` against a local PostgreSQL, 12 tests passed, including two approvals at the same moment
- "The renewal is claimed in the database before finance is called." | src/app.ts:96 | `npm test` against a local PostgreSQL, 12 tests passed
- "There is no recovery for a server that stops in the middle of a payment: a restart brings the sample data back." | src/main.ts:9 | stopped the server in the middle of a payment: after the restart the renewal was back at received
- "No answer from finance means no approval." | src/app.ts:106 | `npm test` against a local PostgreSQL, 12 tests passed; approved with finance down: nothing approved
- "After three attempts the renewal goes back to checked, and the page says so." | src/integrations.ts:7 | approved with finance down
- "If finance saved the charge and all three replies were lost, the page would still say nothing was approved, and a later retry would find the charge by its key." | src/integrations.ts:49 | read the code; the demo loses only the first reply
- "The queue loads with one statement." | src/queries.ts:14 | `npm test` against a local PostgreSQL, 12 tests passed; pressed Measure new query
- "The old way asked for the last note of each renewal separately." | src/queries.ts:28 | pressed Measure old query: 247 statements for 246 rows
- "It still loads the whole list, with no paging, so a much longer list would need more work." | src/queries.ts:16 | read the query: it has no limit
- "The page opens on port 8080." | src/main.ts:6 | `npm start` with `PORT` set for the test run
- "Tests: 12 tests cover the form, the license check, the payment cases, the double click and the queue query." | test/api.test.ts:37 | `npm test` against a local PostgreSQL, 12 tests passed

## Not run

- The live address: this environment's network refuses it, so the steps were done on a local copy. Whether the live copy runs the same code was not checked.
- `npm test` and `npm start` on port 5432: the local database listened on another port.

## Pictures

- `docs/main.webp` and `docs/after.webp`: pending, made later by a script.

## Unsure

- None. Sentences that could not be shown were left out.
