# Claims in the README of fund-data-intake-desk

For the reviewer: numbers that are computed or read from the running page, and what was not checked.

## Numbers

None. Every number in the README is written in the code or the tests.

## Sentences

- "paid out divided by paid in (DPI), and paid out plus NAV divided by paid in (TVPI)" | src/api.ts:43 | read the two ratios
- "A request for client data runs in one transaction, under a limited role, for one client." | src/db.ts:73 | read each caller in api.ts, intake.ts, mcp.ts and server.ts
- "An agent call that fails uses a second one, to write the audit entry." | src/mcp.ts:41 | read the catch block

## Not run

- Every Try it step was run on the live address. Every command in Run it was run, with Node 22 and PostgreSQL 15.
- Erasing an investor was read in the code and not pressed on the shared demo.
- The container image was not built, and the README does not mention it.

## Pictures

Taken by us from the live address with a headless browser at 1360 px width, with no change to the page. `main.webp` shows the desk after step 3, before the replay. `after.webp` shows step 5. Both are cropped at the top or bottom only.

## Unsure

Nothing. Sentences that could not be proved were left out.
