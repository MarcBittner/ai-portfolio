# Claims

- "A repeated event is counted once." | src/indexer.ts:60 | npm test; live button reported 30 of 30 ignored
- "A rewritten block is spotted by its hash." | src/indexer.ts:74 | live reorg showed the rollback note
- "Shipping waits for 10 confirmations." | src/app.ts:131 | live Ship refused at 1 of 10, allowed after mining
- "Cached listings go stale together." | src/cache.ts:13 | npm test (hit, then miss after mining)
- "Visitors share the data, so press Reset demo first." | src/app.ts:213 | read app.ts
- "Data: NFTs, listings and two starting orders are seeded." | src/market.ts:38 | live orders table

## Not run

- Container build. Tests ran against PostgreSQL 16, not 15.

## Pictures

Pending.
