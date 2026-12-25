# Claims

- "The data checks run real SQL." | src/server/checks.ts:125 | suggested fixes pass in tests; "client_id = 1" fails for a second client; typed totals fail on the second data set
- "Limit: a query written to fit can still pass, such as one that types out the expected task titles or picks a name from the user id." | src/server/checks.ts:114 | a UNION of the three titles passed T-1043; a second reader passed T-1041 with names picked from the user id
- "A runaway query is stopped." | src/server/checks.ts:14 | test runs an endless recursive query: stopped
- "Limit: only three check requests run at once, and the next one gets \"Busy\"." | src/server/app.ts:48 | read
- "The styling ticket is read, not run." | src/server/checks.ts:74 | a single comment line holding the three class lists passed T-1044
- "A WITH query that ends in a delete still runs, but only on the throwaway database." | src/server/sqlrun.ts:18 | ran WITH a AS (SELECT 1) DELETE FROM tasks: not refused

## Not run

- Docker was not used. All Try it steps were run on the live address with Chromium; `npm ci` and `npm test` were run in a copy of the folder.

## Pictures

pending

## Unsure

