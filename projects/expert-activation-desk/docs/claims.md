# Claims

- "Tested with Node 22.24; `package.json` asks for 22.18 or newer." | package.json:5 | npm test on Node 22.24.0 passed
- "A repeated vendor request returns the first record." | src/workflow.ts:43 | npm test: "a lost reply is retried without creating a second contract" passed; live demo step 2 showed DOC-106 requested 2 times
- "A running step is locked in the database." | src/workflow.ts:56 | npm test: three runDue calls at once left each payout record with requests = 1
- "A timed out payment is tried three times, then waits for a person." | src/workflow.ts:85 | npm test: "after 3 tries" asserted; live history showed tries 1, 2, 3 about 2 and 4 seconds apart
- "An action carrying an old version number is refused." | src/workflow.ts:107 | npm test: a second retry with the old version returned 409
- "Anyone who reaches it can act on the data or reset it." | src/server.ts:73 | live demo and tests post without any sign-in

## Not run

- `docker build` and `docker run`: no image builds on this machine.

## Pictures

- pending

## Unsure

- none
