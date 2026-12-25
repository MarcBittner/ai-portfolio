# Claims

- "The order, ledger and dead letter routes read it from there." | src/server.ts:72 | read route
- "A company id in the request body or an extra header changes nothing." | src/service.ts:80 | Run every check live; npm test
- "The lookup filters on company and id, so it answers 404 as for an unused id." | src/service.ts:109 | live Read order 1 gave 404
- "Only HS256 is accepted, and signature, issuer, audience, expiry and the shape of the company name are checked." | src/jwt.ts:27 | npm test jwt case; live isolation checks
- "Ledger lines are unique per company, order and account." | src/db.ts:21 | read schema and post
- "Runs eleven checks and shows expected and actual results" | src/service.ts:170 | live Run every check: 11 rows pass
- "Posts three ledger lines, retries failures, parks dead letters" | src/service.ts:140 | read post
- "A message is hidden for 30 seconds after a receive and, after three failed receives, moves to the dead letter list on a later worker run." | src/queue.ts:40 | live page: fourth worker run moved it
- "The check compares the PostgreSQL function with the TypeScript copy over 77 amount and rate pairs." | src/service.ts:160 | live page: 77 cases, 0 mismatches; truncating 22
- "A token lasts 15 minutes." | src/service.ts:64 | read token ttl 900

## Not run
- The Dockerfile was not built. The SQL Server procedure was not run.

## Pictures
pending

## Unsure
none
