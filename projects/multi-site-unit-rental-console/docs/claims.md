# Claims

Runs were made on a local copy: `npm install`, `npm run build:web`, `npm start`. A Chromium browser did the page steps.

- "**One unit gets one active lease.**" | src/units.ts:62, src/db.ts:22 | 40 parallel `POST /api/leases` for one free unit: one 201 and 39 times 409. **Two renters at once** on the page: 201 and 409.
- "**The report repair changes speed, not the answer.**" | src/incident.ts:37, src/incident.ts:61, test/app.test.ts:55 | On the page: 841 queries in 1119 ms without the index, 5 ms with it, one joined query in 3 ms, 62 leases each time. `npm test` passes the comparison of both versions.
- "**The query plan on the page is the database's own.**" | src/units.ts:37, src/incident.ts:60 | The search over all sites printed `USE TEMP B-TREE FOR ORDER BY`; the plan changed when a site was picked and when the index was applied.
- "**The patch review is a fixed list of rules.**" | src/review.ts:13 | The hotfix sample gave six findings, the reviewed one none. Two patches made to slip through were approved: SQL joined as `"DEL" + "ETE FROM ..."`, and a loop calling another function that would query.
- "The page shows more than 800 queries, the time they took, and 62 late leases." | src/incident.ts:45, src/incident.ts:61 | Page run: 841 queries, 62 leases. Each unit rented at Site 01 adds one query.
- "Press **Run report: single joined query** to get the same 62 leases from one query." | src/incident.ts:33 | Page run: 1 query, 62 leases.
- "Six rules look at the added lines and at whether a test file changed." | src/review.ts:33 | Counted the rule names: sql-concat, query-in-loop, select-star, debug-log, no-test, too-big.
- "A search over all sites still sorts the free units before it takes a page." | src/units.ts:29 | `GET /api/units?limit=8&minSqft=50`: the plan ends in `USE TEMP B-TREE FOR ORDER BY`.
- "**Tests:** seven tests run against a smaller data set." | test/app.test.ts:9 | `npm test`: 7 tests, 7 pass.

## Not run

- The live address: the network here refuses it. The five Try it steps were done on the local copy instead, and each gave the result described.

## Pictures

Pending: `main.webp` and `after.webp`.

## Unsure

None.
