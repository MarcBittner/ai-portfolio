# Claims

- "A flag needs a sample before it is called broken." | src/verdict.ts:30 | judge() called with 99 users (waiting), 100 users and a small z (healthy), gaps of 1.9 and 2.0 points (healthy), 2.1 (broken)
- "It needs at least 100 users with the feature and 100 without, a z score above 2.58 between the two error rates, and an error-rate gap above roughly 2 points." | src/verdict.ts:30 | same calls as above; the comparison is floating point, so a gap of exactly 2 points can fall either side
- "A dropped client catches up from where it stopped." | src/flags.ts:58 | app: cut 10 clients, turned checkout on, row went from 30 of 40 to 40 of 40 with 10 caught up
- "The limit: the server keeps the last 100 changes in memory." | src/flags.ts:9 | since() 100 changes back returned 100 changes, 101 back and another epoch returned null (full set)
- "A missed change keeps serving the old feature." | src/demo.ts:89 | cut 10 clients, turned checkout off: new exposure events still had 11 "on" rows, and 10 clients still held the flag as enabled
- "Values placed into the SQL are checked first." | src/queries.ts:5 | healthSql with "x' OR 1=1 --" and "ab_c" threw; seriesSql with bucket 1.5 threw
- "The last four changes and how many of the 40 simulated clients applied each." | src/demo.ts:47 | read the slice that keeps four rows; app showed rows 1 to 3
- "The new row shows 30 of 40." | src/demo.ts:109 | pressed Cut then Turn on in Chromium; row read 30 of 40 (40 clients, 10 cut)
- "A few seconds later it shows 40 of 40, with 10 under Caught up after reconnect." | src/demo.ts:109 | same run, about 10 s later
- "Six lines read Pass." | src/conformance.ts:27 | pressed Run SQL checks, six Pass lines
- "The query written for seven database engines, with checks that run on the built-in one" | src/dialects.ts:19 | counted the entries; read the SQL checks route
- "Events older than about two minutes are deleted." | src/demo.ts:94 | read the prune call (24 buckets of 5 s plus 1 s)

- "Restores the starting flags and builds two minutes of new traffic" | src/demo.ts:49 | read reset(): 24 buckets of 5 s filled before now; app showed counts again right after Reset demo

## Not run
- The live address: this session's network does not allow it. The Try it steps were done in Chromium on a local build (npm run build, node dist/src/main.js).
- The Postgres test: no DATABASE_URL set here; npm test reported 9 passed, 1 skipped.

## Pictures
Pending.

## Unsure
None.
