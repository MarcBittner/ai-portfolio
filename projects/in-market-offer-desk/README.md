# in-market-offer-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://in-market-offer-desk-demo.tanglement.dev

![campaign builder and results](docs/screenshot.png)

A brand marketer wants to send an offer to shoppers who are close to buying, without paying a discount to people who would have bought anyway. This demo ranks shoppers by what they did recently, builds the campaign, holds some of them back, and reports what the offer added compared with that held-back group. The brand, shoppers and orders are invented, and nothing is sent.

## Try it

1. Press **Reset sample data**. **Who this reaches** shows 47 shoppers who get the offer and 14 held back, with one sample message per channel.
2. Change **Discount budget $** to `100`. Fewer shoppers get the offer, and the sentence below counts who is past the budget. Change it back to `1500`.
3. Press **Launch campaign**, then **Simulate one week of orders**. **Campaign results** compares the two groups and says what the offer added in sales and what it cost in discounts.
4. Under **Shopify order feed**, press **Send a test order**. It reads **Order stored.**
5. Press **Send the same order again**. It reads **Duplicate delivery ignored.** and the order is not counted twice.

## Why it is built this way

- Some shoppers get no offer on purpose. Sales after a discount are not the same as sales caused by it. With fewer than 10 held back, the report says it cannot tell.
- Intent is computed in SQL from raw events. A checkout counts for more than a view, and each signal loses half its weight every three days, so the audience is who is shopping now.
- The budget caps the expected discount and spends it on the strongest intent first. It is a forecast, so actual discounts can differ.
- The order webhook checks Shopify's signature, stores each delivery and order once, and credits a campaign code only to a shopper that campaign offered it to.

## Technical details

- TypeScript throughout: React 18 built with Vite, and an Express API on Node 22.
- PostgreSQL 15 with parameterised SQL. The intent score is one query with a window function.
- One Docker image that starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data is rebuilt on each start, and visitors share it.
- Tests (Vitest, run in CI): audience rules, budget cap, lift arithmetic, and the API against a real PostgreSQL, including a bad signature and a repeated delivery.
- `SHOPIFY_WEBHOOK_SECRET` sets the signing secret. Without it a random one is made at start, and only the built-in test buttons can sign orders.
- Messages are fixed templates filled from the shopper's data. Purchases in the simulated week are generated, not observed.
- Not included: sending, sign-in, more than one brand, installing as a Shopify app.

```sh
docker build -t in-market-offer-desk . && docker run -p 8080:8080 in-market-offer-desk
```
