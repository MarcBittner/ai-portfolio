# Claims

Run on 24 December 2026 against `java -jar build/libs/app.jar`, with Chromium for the page and curl for the API.

- "**A booking that does not balance is refused.**" | src/main/java/ledger/Engine.java:74 | JUnit unbalancedTransactionIsRefused passes. `schema.sql` has no balance check, and the README says so
- "**A retry does not pay twice.**" | src/main/java/ledger/Engine.java:140 | sent the same deposit again: Idempotent-Replay true, no new booking. Break attempts: eight parallel posts with one key gave one booking, and a refused request left its key free
- "**Entries are not edited.**" | src/main/resources/schema.sql:54 | pressed Edit an entry: blocked true. JUnit ledgerEntriesCannotBeEdited passes
- "**A payment cannot skip a step.**" | src/main/java/ledger/Engine.java:184 | break attempt: pressed Settle it now on a new reimbursement: 409, allowed from [SENT]. JUnit lifecycleKeepsTrialBalanceAtZeroAndRejectsSkippedStates passes
- "**A repeated bank check does not repeat its findings.**" | src/main/java/ledger/Engine.java:293 | pressed One line 1.00 short twice: one break on file. JUnit reconciliationFindsTheBreakAndRerunsDoNotDuplicateIt passes
- "**Money:** amounts are whole cents in US dollars, from 1 cent to 1,000,000.00 dollars per request." | src/main/java/ledger/Engine.java:35 | posted 0, 1, 100000000 and 100000001 cents: 400, 200, 200, 400. 100,000,000 cents divided by 100 is 1,000,000.00 dollars
- "Below the balances the page says "Trial balance 0.00" and "consistent"." | src/main/resources/static/index.html:59 | read on the page after Load the sample day

## Not run

- Every step on the live address https://reimbursement-ledger-core-demo.tanglement.dev: the network policy of the session that wrote this refuses the host. The steps were walked in Chromium against the same code running locally.
- `docker build` with the Dockerfile: no Docker daemon in that session. The README does not print the command.
- A second copy of the service on one database: the database lives inside the process. The sentence rests on `synchronized` in `Engine.java`.

## Pictures

- `docs/main.webp` and `docs/after.webp` are pending. A script adds them later.

## Unsure

- Nothing left. Sentences that could not be shown were removed.
