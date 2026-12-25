# Claims checked

- "**One card and one chart serve shopper and dealer.** `OfferCard` and `PriceCurve` take props and hold no data of their own, so both screens draw an offer the same way." | src/components/OfferCard.tsx:5 | read both: no hooks, no queries
- "The rating badge, offer card, price chart, loading line and error notice with fixed props" | src/pages/Components.tsx:11 | read the examples list
- "Great means at most 35% of local sales were below the price after any program saving." | src/server/market.ts:16 | `npm test` rating test
- "Fair means at most 65%." | src/server/market.ts:16 | `npm test` rating test
- "Each vehicle and area gets 180 invented sales from a seeded generator, so the numbers repeat after a restart." | src/server/data.ts:43 | page reads "180 local sales"
- "A dealer offer must be between 90% and 115% of MSRP, with each bound rounded to the nearest $50." | src/server/data.ts:49 | price 100 refused, naming $34,600 and $44,200
- "They live in memory, for up to 500 visitors, and go when the server restarts." | src/server/market.ts:6 | read
- "Type 43000 and press **Publish offer**." | src/server/data.ts:51 | 43000 is inside the range $34,600 to $44,200; published in the browser walk

## Not run
- The Dockerfile: no Docker daemon.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp later.

## Unsure
None.
