# Claims

- "Totals are not stored." | src/server/db.ts:12 | read schema: events only
- "When the indexer drops events after a reorg, the next dashboard read is already right." | src/server/app.ts:100 | live: reorg took 150 points off; npm test
- "A changed hash shows a reorg even at the same height." | src/server/indexer.ts:60 | read unwind; live reorg at block 68
- "It passes a list of read methods and signed, value-free calls to the campaign contract." | src/server/app.ts:20 | npm test filter case
- "Other methods are refused." | src/server/app.ts:21 | npm test filter case
- "It sends no transaction, and the server deletes the nonce on the first signed attempt." | src/server/app.ts:70 | npm test signature case
- "the app drops and recreates its tables on start." | src/server/db.ts:10 | read openDb
- "The lag alert fires when the indexer is more than 2 blocks behind." | src/server/monitor.ts:3 | live stall: lag 5 alerted
- "The last one is refused because it would pass 70% loan-to-value." | contracts/CampaignPool.sol:71 | live page showed the refusal
- "A stall adds five new claims and ends by itself after 90 seconds." | src/server/app.ts:135 | live: 5 more wallets; the timer was read, not waited for
- "You see zero points and a rank." | web/App.tsx:90 | live page: 0 points, rank 27 of 31

## Not run
- npm ci, typecheck, test, build and start were run with a local PostgreSQL 16 and anvil 1.3.6. The Dockerfile was not built.

## Pictures
pending

## Unsure
none
