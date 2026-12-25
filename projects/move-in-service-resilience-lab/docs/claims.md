# Claims

- "With keys on, a retry reuses the same key." | src/orchestrator.ts:37 | live demo: keys off gave 50 duplicate charges, keys on gave 0
- "With the breaker on, a failing partner is skipped for a while." | src/resilience.ts:18 | live demo: insurance down, breaker open, 200 calls skipped
- "After 15 straight failures its breaker opens." | src/resilience.ts:41 | npm test, breaker tests
- "Each task of a move-in runs on its own." | src/orchestrator.ts:58 | live demo: insurance down, 100.0% of other tasks done
- "Limit: nothing retries a deferred task later." | src/orchestrator.ts:53 | read the code: runTask returns a status and no queue exists
- "Each partner has a call limit of 40." | src/orchestrator.ts:8 | live demo: peak 40
- "Limit: a call that times out frees its place while the partner may still be working on it." | src/resilience.ts:73 | probe with insurance down and breaker off: caller peak 40, partner-side peak 160
- "Requirement, target, measured value and result for four decisions" | src/adr.ts:6 | live demo decisions table
- "A burst is capped at 400 move-ins." | src/run.ts:7 | POST /api/run with count 9999 ran 400
- "One run happens at a time for each server process, and a second request is turned away while it runs." | src/server.ts:35 | local server: second POST answered 429

## Not run

- Run it: `git clone` was not run; a copy of the folder was used, with Node 22.24, and `npm install`, `npm test` (11 passed) and `npm start`.
- Try it: all five steps were done on the live address with a headless browser. On the first normal-day run the time target was missed (p95 472 ms).

## Pictures

Pending.

## Unsure

Nothing.
