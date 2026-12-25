# Claims in the README

- "Duplicate trigger does not make a second order." | server/service.ts:197 | npm run test:unit and local UI: Duplicate trigger left one order
- "Each order has a key made of the rule, the price candle and, for a manual firing, a trigger id." | server/service.ts:196 | read createIntent and init
- "Limit: pressing **Fire now** twice can place two orders." | server/service.ts:363 | read fireRule
- "A retry reuses the key." | server/service.ts:239 | local UI: retry returned the existing exchange order
- "The simulated exchange looks the key up before it accepts an order, so a retry after a timeout finds the first one." | server/service.ts:239 | npm run test:unit
- "A mismatch is repaired by adding ledger entries." | server/service.ts:469 | local UI step 4; npm run test:unit
- "The page's repair button appends two adjusting rows for that order and leaves older rows as they were." | server/service.ts:468 | npm run test:unit
- "Limit: each row carries a chained hash, but no screen or route checks the chain." | server/service.ts:129 | searched the code for a hash check: none
- "The browser and the server share one rule validator." | web/src/Builder.tsx:128 | local UI: threshold 0 gave an error and Save rule was off
- "Creates, edits, switches and deletes rules of four condition kinds" | server/engine/rules.ts:25 | local UI and npm run test:unit
- "Data: two invented assets with 720 seeded price candles each, five starting rules and opening balances of 10000 PUSD, 50 NMB and 20 QTZ." | server/engine/candles.ts:4 | npm run test:unit
- "Faults: with **Fire now** or the price feed, orders 2, 4, 6 and 8 of a session are set to be rejected, timed out, filled late and answered twice." | server/engine/exchange.ts:3 | npm run test:unit
- "Limits: 30 rules and 300 orders in a session." | server/service.ts:21 | read the caps
- "each `npm start` drops the app's database on the MongoDB server it is given, unless `MONGO_RESET=0` is set." | server/index.ts:25 | read main

## Not run

- There is no live demo. The Try it steps were run locally in a fresh browser session against MongoDB 7 in Docker.
- The Dockerfile was not built. The browser tests passed only with the browser path set in a scratch copy of the Playwright config.

## Pictures

pending

## Unsure
