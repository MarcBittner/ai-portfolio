# Claims

- "A move needs a clean comparison." | src/platform.ts:112 | live demo: shadow with the first-draft port gave 409 with 19 differences
- "The server refuses shadow or the new platform while the chosen port prices a sample item differently." | src/platform.ts:112 | same walk
- "It refuses a request for the new platform when the chain is not in shadow." | src/platform.ts:110 | live demo: 409 "run in shadow before serving from the new platform"
- "Going back to the old system has no condition." | src/platform.ts:109 | pressed Roll back to legacy
- "Differences are traced to rules." | src/platform.ts:95 | live demo listed a rule per row
- "Money is held as whole numbers." | src/db.ts:8 | read schema; npm test 6/6
- "The price table ignores old versions." | src/store.ts:9 | live demo: redelivered events came back stale
- "The database keeps chains apart." | src/db.ts:62 | live demo Run the checks: 3 pass
- "With the first sample chain and untouched data, 19 of 24 prices differ, and the table names the rule behind each." | src/platform.ts:96 | live demo
- "There is no password." | src/server.ts:45 | POST /api/token takes only a chain id
- "Price changes: shop items only, in whole cents, up to $1,000." | src/platform.ts:132 | read
- "Limits: routes that read a request body reject one over 16,384 bytes." | src/server.ts:22 | read

## Not run
- `npm start`: not started locally; Try it was done on the live demo. `npm install`, `npm test` and `npm run typecheck` were run.

## Pictures
pending

## Unsure
- none
