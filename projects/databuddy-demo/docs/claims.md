# Claims

Run locally on 2026-12-24 with Bun: `bun install`, `bun run typecheck`, `bun run build`, `bun test` (14 passed), `bun run start`.

- "All events, visitors and releases are invented and generated in code." | src/gen.ts:26 | read the generator; the server reads no data file
- "The first is accepted and the second is counted as a duplicate." | src/ingest.ts:117 | did step 3 in the local app: accepted 1, then duplicates 1
- "The page sends 30,000 events, repeats some on purpose, and shows how many were stored." | web/ingest.tsx:101 | did step 4 in the local app: 4,000 duplicates absorbed, 30,000 of 30,000 stored
- "The answers match, and the times do not." | src/perf.ts:33 | did step 5 in the local app: "All three return the same answer"; 82.83 ms, 62.26 ms and 0.57 ms in this run
- "**Each group is compared with its own past.**" | src/detect.ts:111 | read the incident in the local app; the all-traffic rate was 7.0% against 8.1% and did not alert
- "The signup rate of all visitors barely moved, but one browser's rate fell from 8.0% to 0.4%." | src/detect.ts:163 | same screen: 0.4% of sessions, expected 8.0%
- "In our run a normal Saturday evening was flagged." | src/detect.ts:55 | applied the fix and moved the clock 48 hours: "sessions down" from 12-12 18:00 to 21:00, a Saturday on which the generator makes fewer visits
- "**A repeated event is stored once.**" | src/ingest.ts:59 | step 4; also cleared the memory with a reset, moved the clock and sent an old id again: accepted a second time
- "**Visitors are counted without cookies or stored addresses.**" | src/ingest.ts:14 | read a stored row: a 16-character id, no address; test "visitor id rotates by day and by site, ignores the last IP octet, and never contains the IP" passes
- "**Dashboards read small hourly tables.**" | src/db.ts:43 | step 5: 3,155 rows read instead of 351,858; test "rollups equal the raw table" passes
- "14 days of events are made at each start, about 347,000 rows." | src/model.ts:9 | the health route and the page count 347,078 events after a reset
- "An event you sent before moving the clock is dated one second earlier and stays until a restart." | src/ingest.ts:103 | sent an event, reset, counted: 347,079 events, one more than the seed

## Not run

- Live address: this session's network refuses it. All Try it steps were done in a browser on the local build.
- Waiting ten real minutes for a repeated id: the memory was cleared with a reset instead.

## Pictures

Pending. `docs/main.webp`: Investigation after a reset. `docs/after.webp`: after Try it step 2.

## Unsure

Nothing.
