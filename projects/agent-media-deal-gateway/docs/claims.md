# Claims

- "One core books each deal." | src/app.ts:47 | read: REST, MCP and A2A call createDeal; live demo booked through each
- "All three front doors book through the same function, with the same price floor and stock checks." | src/core.ts:89 | read createDeal and its three callers
- "A retried booking does not buy twice." | src/core.ts:96 | live demo replay returned deal_000001 with status 200; test "same idempotency key and body replays" passes
- "After a deal is booked, its idempotency key with the same placement, quantity and price returns that deal." | src/core.ts:95 | probe: an added field still replayed with 200
- "Stock does not go below zero." | src/core.ts:108 | burst on the live demo ended at 0, probe asking for 9e9 got 409
- "Booking needs booking rights." | src/core.ts:55 | probe: read-only key refused with 403 on A2A, allowed to search on MCP
- "A client can catch up." | src/server.ts:25 | read; test "events can be resumed after a sequence number" passes
- "Three demo keys with read or booking rights, and a request limit for each" | src/core.ts:11 | probe: 100 calls then 429
- "Each key has 100 booking or lookup calls in hand, refilled at 50 a second." | src/core.ts:46 | probe stopped at 100 with 429
- "Only the latest 500 are kept, and one burst passes that." | src/core.ts:78 | probe: 600 bookings left 500 events
- "A bid within 10 percent below gets a counter at the floor." | src/core.ts:128 | live demo Bid 7% under returned counter at 26000000

## Not run

- The Docker image was not built.

## Pictures

pending

## Unsure

none
