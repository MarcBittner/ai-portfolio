# Claims checked

- "A campaign is judged on the first order of each new customer it brought." | src/store.ts:141 | `npm test` (13 passed); Import both in the app: Towels shows $79 per new customer against $24 and Losing money
- "A link with no tag reads as Not tracked, not as losing money." | src/domain.ts:71 | judge() called from the built app: untagged, active, in stock gave "untracked"; out of stock gave "out-of-stock"; paused gave "paused"
- "A repeated import does not count an order or a day of spend twice." | src/store.ts:73 | POST /api/connect/shopify twice added 198 then 0; POST /api/connect/ads three times added 150, 0, 0 rows with 0, 10, 0 restated
- "A pause or a new tag goes to the ad platform before the database." | src/store.ts:174 | Pressed Pause campaign and Add tracking tag; read the order of calls in apply(); POST /api/actions/S-101 and a second POST of S-102 answered 409
- "Press **Sync Shopify again** and **Sync ads again**. **What happened** reports 0 new orders and the campaign days the platform restated." | src/connectors.ts:126 | Try it run in Chromium on the live address and locally: "0 new" and "10 restated"
- "Press **Import ad spend**. **What to do this week** appears with four actions, followed by **Campaign results, last 30 days**." | src/domain.ts:87 | same run: "4 open actions."
- "The last six imports and actions" | src/store.ts:123 | read the query; the app listed six lines after the sixth event

## Not run
- The Docker image: no Docker daemon in this session. The commands under Run it were run without Docker, against PostgreSQL 16.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp later.

## Unsure
None.
