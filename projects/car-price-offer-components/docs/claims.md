# Claims checked against the code

- "**One card and one chart serve shopper and dealer.** `OfferCard` and `PriceCurve` take props and hold no data of their own" | src/components/OfferCard.tsx, src/components/PriceCurve.tsx | read both: no hooks, no queries
- "Each shared component with fixed props, including the empty and error states" | src/pages/Components.tsx | listed RatingBadge, OfferCard, PriceCurve, Loading, ErrorNotice
- "Each vehicle and area gets 180 invented sales from a seeded generator" | src/server/data.ts localSales | rendered page reads "180 local sales"
- "Great means at most 35% of local sales were below the price after any program saving. Fair means at most 65%." | src/server/market.ts rate | tests/market.test.ts
- "for up to 500 visitors" | src/server/market.ts MAX_VISITORS | read
- "A dealer offer must be between 90% and 115% of MSRP, rounded to $50." | src/server/data.ts floorPrice, ceilingPrice | price 100 refused with "$42,100 and $53,800" for the pickup
