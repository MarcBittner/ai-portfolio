# Claims

Run locally on 2026-12-24 with Bun: `bun install`, `bun run typecheck`, `bun run build`, `bun test` (14 passed), `bun run start`.

- "The starting events, visitors and releases are invented and generated in code." | src/gen.ts:26 | read the generator; the server reads no data file
- "With room in the test store, the page sends 30,000 events, repeats some on purpose, and shows how many were stored." | web/ingest.tsx:101 | did step 4 in the local app: 4,000 duplicates absorbed, 30,000 of 30,000 stored
- "The answers match, and the times do not." | src/perf.ts:33 | did step 5 in the local app: "All three return the same answer"; 82.83 ms, 62.26 ms and 0.57 ms in this run
- "**Groups are compared with their past.**" | src/detect.ts:111 | read the incident in the local app; the all-traffic rate was 7.0% against 8.1% and did not alert
- "In the incident, the signup rate of all visitors fell from 8.1% to 7.0%, too little to alert, but one browser's rate fell from 8.0% to 0.4%." | src/detect.ts:163 | same screen: 0.4% of sessions, expected 8.0%
- "In our run a normal Saturday evening was flagged." | src/detect.ts:55 | applied the fix and moved the clock 48 hours: "sessions down" from 12-12 18:00 to 21:00, a Saturday on which the generator makes fewer visits
- "**A repeated event is stored once.**" | src/ingest.ts:59 | step 4; also cleared the memory with a reset, moved the clock and sent an old id again: accepted a second time
- "**Charts read small hourly tables.**" | src/db.ts:43 | step 5: 3,155 rows read instead of 351,858; test "rollups equal the raw table" passes
- "14 days of events are made at each start, about 347,000 rows." | src/model.ts:9 | the health route and the page count 347,078 events after a reset
- "A pageview sent with **A normal pageview** before moving the clock stays until a restart." | src/ingest.ts:103 | sent an event, reset, counted: one more than the seed

## Not run

- Waiting ten real minutes for a repeated id: the memory was cleared with a reset instead.

## Pictures

Pending. `docs/main.webp`: Investigation after a reset. `docs/after.webp`: after Try it step 2.

## Unsure

Nothing.
