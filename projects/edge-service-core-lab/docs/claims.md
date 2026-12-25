# Claims

- "Four layers each report a decision and a time." | src/app.ts:56 | live address: four trace rows
- "The policy denies it with a 403." | src/app.ts:38 | live: 403 explicit deny on geocode:export
- "On a quiet server, 5 calls pass and 25 get a 429." | src/app.ts:18 | live: 5 and 25
- "It reports 11 of 11 checks passed." | src/conformance.ts:15 | live: 11 / 11
- "A deny beats an allow, and no match is a deny." | src/auth.ts:23 | `npm test` IAM test passed
- "Limit: the match is case-sensitive, so `Restricted-site` is allowed." | src/auth.ts:19 | read globMatch: case-sensitive pattern
- "The limiters count in one shared store." | src/app.ts:47 | live burst: node-1 to node-3 share the limit
- "In a replay of 300 calls, per-server counters let all 300 through a limit of 100, and the shared counter lets 100." | src/limiter.ts:80 | live and test: 300 and 100
- "Concurrent misses for one tenant and place become one backend call." | src/cache.ts:44 | test and conformance: 1 upstream call
- "Limit: an answer lasts at most 35 seconds, and a full cache of 500 drops it sooner." | src/app.ts:50 | read cache settings; live: stale then 503 for a new place
- "The error budget is arithmetic." "99.99% over 30 days is 259.2 seconds." | src/slo.ts:25 | test: 259.2
- "Rate limit:** it counts by clock second and weighs in the previous one, so it only approximates a sliding window. The free plan is set to 5 and the pro plan to 50." | src/app.ts:7 | read PLAN_LIMIT and window
- "Burn rate:** the page rule fires when both the 1 hour and 5 minute ratios burn at 14.4 times the budget, after rounding to one decimal." | src/slo.ts:58 | test and live: YES at 20x and 16x
- "signing and checking of expiring tokens is in `src/auth.ts` and tested, but no route uses it." | src/auth.ts:49 | searched: signToken is only imported by the test
- "Tests:** 8 tests." | test/core.test.ts:10 | `npm test`: 8 passed

## Not run

- `npm start` locally: the Try it steps were run on the live address. `npm install`, `npm test` and typecheck were run.

## Pictures

Pending. main.webp: after step 1. after.webp: after step 5.

## Unsure

Nothing.
