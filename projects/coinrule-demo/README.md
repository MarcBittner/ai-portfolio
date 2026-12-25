# Rule run desk

[![Live demo: none](https://img.shields.io/badge/live_demo-none-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/coinrule-demo)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![MongoDB](https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/)

Someone who trades by rules needs an order to go out once, even when the exchange is slow to
answer, and needs their own records to agree with the exchange. This desk runs trading rules on
paper money against a simulated exchange and shows what happens when things go wrong.

**Live demo: [none right now, source code](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/coinrule-demo)**

Every price, balance and order is invented. It is not investment advice.

![The run log with an order that was retried](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coinrule-demo/docs/main.webp)

## Try it

Start the app as shown under Run it, open http://localhost:8080 and follow these in a new session.

1. On **1. Rule builder**, pick **Dip buy** under **Template**. Set the percent box to 0 and an error appears. Set it to 5 and press **Save rule**.
2. Open **2. Run log and chaos**. Press **Fire now**, then **Duplicate trigger**. There is still one order, and the log says it placed no new one.
3. Press **Fire with exchange timeout**. The order shows a timeout, a retry after 500 ms with the same key, then filled.
4. Press **Fire with late fill**, open **3. Reconcile and backtest** and press **Repair with adjusting entry**. The ledger and the exchange match again.
5. Go back and press **Fire with reject**, then **Repair (re-send once)** on that order. It fills. Then open the third tab and press **Run backtest**.

## Screens

| Screen | What it does |
|---|---|
| 1. Rule builder | Creates, edits, switches and deletes rules of four condition kinds |
| 2. Run log and chaos | Steps the price feed, fires rules with chosen faults and lists recent orders and events |
| 3. Reconcile and backtest | Compares balances, shows recent ledger rows and compares a rule with buy-and-hold |

## Why it is built this way

- **Duplicate trigger does not make a second order.** Each order has a key made of the rule, the price candle and, for a manual firing, a trigger id. Limit: pressing **Fire now** twice can place two orders.
- **A retry reuses the key.** The simulated exchange looks the key up before it accepts an order, so a retry after a timeout finds the first one. Limit: the exchange is part of this app, so it shows the pattern and not how a real exchange behaves.
- **A mismatch is repaired by adding ledger entries.** The page's repair button appends two adjusting rows for that order and leaves older rows as they were. Limit: each row carries a chained hash, but no screen or route checks the chain.
- **The browser and the server share one rule validator.** Both call `validateRule`, so the form shows the reasons before you save. Limit: a valid rule can still produce an order the balance cannot cover.

No AI model is used.

![A late fill shown as a mismatch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coinrule-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|/api with session id| A[app.ts: Express]
  M[MCP client] -->|/mcp| A
  A --> S[service.ts: orders and ledger]
  S --> E[engine: rules, prices, backtest]
  S --> X[simulated exchange]
  S --> D[(MongoDB)]
  X --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node.js with Express |
| Page | React, built with Vite |
| Data | MongoDB through the official driver |
| Tests | Vitest with Supertest, and Playwright for the screens |

## Run it

Needs Node.js 22 or later and a MongoDB server. The block below starts one with Docker.

**Warning:** each `npm start` drops the app's database on the MongoDB server it is given, unless `MONGO_RESET=0` is set.

```bash
docker run -d -p 27017:27017 mongo:7
cd projects/coinrule-demo
export MONGO_URL=mongodb://127.0.0.1:27017
npm ci
npm run lint
npm run test:unit
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Data:** two invented assets with 720 seeded price candles each, five starting rules and opening balances of 10000 PUSD, 50 NMB and 20 QTZ.
- **Faults:** with **Fire now** or the price feed, orders 2, 4, 6 and 8 of a session are set to be rejected, timed out, filled late and answered twice. An order the balance cannot cover is rejected first. Retry waits are recorded, not slept.
- **Sessions:** the page keeps an id in browser session storage, and each id gets its own rules, orders and ledger.
- **Limits:** 30 rules and 300 orders in a session. Fees, partial fills and order books are not modelled.
- **MCP:** `POST /mcp` offers three tools: list up to 100 orders, read one order and report the reconciliation.
- **Privacy:** there is no sign-in. Whoever knows a session id can read and change that session.
- **Tests:** rule checks and the backtest, API tests against a real MongoDB, and browser tests of the screens. `npm test` also runs the browser tests, which need Playwright's browser.
- **Not included:** real exchanges, real money, accounts and a hosted demo. This is an independent demo, not affiliated with any trading service.
