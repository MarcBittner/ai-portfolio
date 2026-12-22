# rule-run-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://rule-run-desk-demo.tanglement.dev

![Rule run desk: one rule run for 2000 customers](docs/screenshot.png)

A trading platform lets customers write rules such as "if the price drops 5%, buy". The costly failure is a rule that places the same order twice, or a record that disagrees with the exchange. This demo lets you cause those failures and watch them get handled, for one customer and for two thousand. All data is invented.

## Try it

1. On **1. Rule builder**, open **Template**, pick **Dip buy, only when oversold** and press **Save rule**. The table gains a rule with two conditions joined by AND.
2. On **2. Run log and chaos**, press **Fire with exchange timeout**, then **Duplicate trigger**. There is one order, retried once with the same key, and the log says no new order was placed.
3. On **3. Many customers**, press **Run one trigger for every customer**. 4000 deliveries arrive, 2000 orders are stored and 2000 duplicates are refused.
4. On **2. Run log and chaos**, press **Fire with late fill**. On **4. Reconcile and backtest**, press **Repair with adjusting entry**. The mismatch clears and no earlier ledger row changes.
5. On the same screen, press **Run backtest**. A chart compares the rule with simply holding the asset.

## Why it is built this way

- Each order has a key made from the rule and the trigger, and MongoDB holds a unique index on it. Two workers can race and the database still lets the order in once.
- The simulated exchange dedupes on the same key, so a retry after a timeout returns the first order.
- The ledger is append-only. A repair adds entries, so the history of what happened stays readable.
- The rule checker is one module used by the browser and the server, so the form and the API cannot disagree.

## Technical details

- React 18 and TypeScript (Vite) in `web/`. Node 22 and Express 4 REST API in `server/`. MongoDB 7 through the official driver.
- `server/engine/` holds rule validation, evaluation, the backtester and a seeded price feed as pure functions.
- `server/service.ts` holds the outbox, retries, dead-letter repair, reconciliation and the many-customer run.
- A read-only MCP endpoint (`POST /mcp`) lists orders and reconciliation status.
- One Docker image with MongoDB inside. Data is reset on restart and each visitor gets their own session.
- Tests: Vitest for the engine, Supertest against a real MongoDB for the API, Playwright for the screens including a 390 px phone width.
- Not included: sign-in, a real exchange, fees, partial fills, order books. The many-customer run writes order intents only and does not send them to the exchange.

```sh
docker build -t rule-run-desk . && docker run -p 8080:8080 rule-run-desk
```
