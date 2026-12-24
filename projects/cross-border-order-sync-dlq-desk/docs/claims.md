# Claims

Run locally on 2026-12-24 with Node 22: `npm ci`, `npm run typecheck`, `npm test` (7 passed), `npm run build`, `npm start`.

- "**One key makes one job.**" | src/engine.ts:117 | posted one key twice, the second time with another order id: 202, then 200 with the first job; posted the same order under a new key: two bookings, which is the stated limit
- "**A lost reply does not book twice.**" | src/engine.ts:74 | ran the worker: SO-1003 timed out after booking, the second try returned BK-1003-2 and "Double bookings prevented at the carrier" read 1
- "**Hopeless errors are not retried.**" | src/engine.ts:152 | attempt log after step 3: SO-1005 has one attempt and "not retryable"; SO-1004 has five attempts at 0, 2, 6, 14 and 30 seconds
- "**A late update does not turn the status back.**" | src/engine.ts:190 | sent the four page events: status stayed delivered; posted "picked_up" with a higher number than "delivered": the status became picked_up, which is the stated limit
- "**Virtual clock:** the worker jumps to the next due time, so 30 seconds of waiting pass at once." | src/engine.ts:167 | read "Virtual clock: 30s" after step 3
- "The same id on another shipment is dropped too." | src/engine.ts:186 | posted event id 1 for two shipments: the second answered "duplicate eventId ignored"

## Not run

- Live address: this session's network refuses it. All Try it steps were done in a browser on the local build.

## Pictures

Pending. `docs/main.webp`: after Try it step 3, top of the page. `docs/after.webp`: after step 3, scrolled to the dead-letter queue and the attempt log.

## Unsure

Nothing.
