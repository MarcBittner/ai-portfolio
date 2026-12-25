# Claims

- "B mixes two signals." | src/core/search.ts:70 | npm test; live thermos: A none, B the mug
- "History only lifts offers that already match." | src/core/search.ts:69 | npm test (personalizes only offers that already match)
- "No ship call before the planned sample." | src/core/experiment.ts:75 | live: three batches said Keep running, the fourth Ship B
- "Order numbers are remembered." | src/core/attribution.ts:28 | live: duplicate and expired shown
- "In ranking B, a shopper's past category adds to the score of a matching offer." | src/core/search.ts:69 | read search()

## Not run

- Container build.

## Pictures

Pending.
- "Sample size: the simulation stops at 12000 shoppers per arm." | src/server/app.ts:69 | PLANNED_PER_ARM * 3
