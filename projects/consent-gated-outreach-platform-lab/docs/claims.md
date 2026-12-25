# Claims

Run locally on 2026-12-24 with Node 22: `npm install`, `npm run typecheck`, `npm test` (12 passed), `npm start`. Also a throwaway script that delivered 3,000 random shuffles of change events, with repeats, to the platform class.

- "All companies, people and contact details are invented." | src/platform.ts:12 | read the seed: made-up ids, `.example` addresses, generated numbers
- "The copy is now wrong in one row." | src/platform.ts:71 | did step 1 in the local app: 0 applied, 1 row differs; reconcile answered repaired 1, remaining 0
- "One change is applied, the old and repeated ones are ignored, and no row differs." | src/platform.ts:58 | did step 2 in the local app: applied 1, duplicate 1, stale 1, 0 rows differ
- "Press **Set clock to 14:00**, then **Send as acme** again: it is queued." | src/platform.ts:120 | refused at 23:00; after the clock change alone the outbox held 0, after the second send 1
- "**No clear yes means no message.**" | src/platform.ts:113 | did step 3 in the local app: three refusals with 403; queued a message, revoked consent, ran the worker: it was sent, which is the stated limit
- "**Order and repeats do not change the result.**" | src/platform.ts:61 | 3,000 shuffles with repeats: 0 rows differed from the source
- "A lost change is different: the copy stays wrong until that change is delivered again, a newer change for that person arrives, or you reconcile." | src/platform.ts:58 | dropped one change, 1 row differed; each of the three repairs left 0; dropping it again, or a change for another person, left the row wrong
- "**One tenant cannot use up another's sends.**" | src/platform.ts:100 | did step 4 in the local app: acme got 429, globex 202; five refused sends in a row were followed by 429
- "**The same request is queued once.**" | src/platform.ts:127 | test "same idempotency key queues once and delivers once" passes; the key is compared without the person, seen when a reload test returned the old result for another person
- "**A long outage does not cause double sends.**" | src/platform.ts:150 | did step 5, brought the provider back and ran the worker: nothing sent, review shows duplicateDeliveries 0
- "The price is that those messages are not delivered." | src/platform.ts:146 | same run: the dead messages stayed dead
- "A person of another tenant gets 404, and an unknown id gets 403." | src/platform.ts:124 | pressed the globex button and sent to "nobody": 404 "not found" and 403 "unknown person"

## Not run

- Live address: this session's network refuses it. All Try it steps were done in a browser on the local build.

## Pictures

Pending. `docs/main.webp`: step 1 before the reconcile. `docs/after.webp`: after step 5.

## Unsure

Nothing.
