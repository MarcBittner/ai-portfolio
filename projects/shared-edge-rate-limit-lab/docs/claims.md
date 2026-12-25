# Claims checked

- "One shared bucket holds the plan across nodes." | src/store.ts:13 | local run of step 1: 36 per node, 12 shared, 13 permitted; npm test property case
- "Failure behaviour is a setting with a visible cost." | src/limiter.ts:42 | local run of step 2 at 99.99 and 99.999; step 5 gave 503 when closed, 200 when open
- "Concurrent misses share one fetch." | src/cache.ts:20 | local run of step 3: 200 calls plain, 1 shared
- "For live requests it does not limit, because a new limiter is made for each request." | src/server.ts:14 | store taken down with local fallback, Send 15: all 200
- "about ten pass" | src/auth.ts:49 | local run of step 4: 10 of 15
- "Counting on each node separately allows 36 of 60 requests; one shared limit allows 12." | src/sim.ts:16 | local run of step 1
- "11.6%" | src/budget.ts:5 | local run of step 2

## Not run

The live address answered 404 on 2026-12-24, so every Try it step was run on a local copy.

## Pictures

Pending.

## Unsure

Nothing.
