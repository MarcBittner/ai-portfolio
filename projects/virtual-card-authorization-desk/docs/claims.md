# Claims

- "The model does not decide a charge." | src/server.ts:60 | /api/explain runs after the scenario decisions; live demo
- "A draft is checked before it is shown." | src/explain.ts:39 | live demo showed "model draft rejected: it did not say the charge was declined"
- "One card is decided one charge at a time." | src/engine.ts:66 | live demo race; npm test: 50 concurrent charges stay under the limit
- "A slow risk check has a fallback." | src/engine.ts:96 | npm test: stand in for small, decline large
- "Once the card rules pass, a charge of 50 dollars or less is approved on them, and a larger one is declined, within the 250 ms deadline." | src/engine.ts:30 | npm test
- "Release limit: a change is blocked if more than 0.5% of charges approved today would be declined, or if a charge refused by the merchant lock would now pass." | src/traffic.ts:116 | live demo Tighten merchant lock blocked at 78.5%
- "Its cards are shared by all visitors and reset when about 500 request ids are stored." | src/server.ts:73 | read; not run
- "The six failures with protections on and off" | src/scenarios.ts:16 | npm run eval: 6/6 on, 2/6 off
- "A thousand simulated authorizations against four service targets" | src/traffic.ts:14 | live demo

## Not run

- The reset at 500 request ids.

## Unsure

- none

## Pictures

- pending
