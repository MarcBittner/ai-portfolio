# Rule run desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rule-run-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![MongoDB](https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/)

People who trade on rules such as "if the price drops 5%, buy" are hurt when one trigger places
two orders, or when their records disagree with the exchange. This demo lets you cause those
failures and watch how they are handled.

**Live demo: [rule-run-desk-demo.tanglement.dev](https://rule-run-desk-demo.tanglement.dev)**

The assets, prices, exchange and balances are invented, and no real money moves.

![The run log after an exchange timeout and a duplicate trigger](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rule-run-desk/docs/main.webp)

## Try it

1. On **1. Rule builder**, open **Template**, pick **Dip buy, only when oversold** and press **Save rule**. The new rule shows two conditions joined by AND.
2. On **2. Run log and chaos**, press **Fire with exchange timeout**, then **Duplicate trigger**. There is one order with two attempts on the same key, and the log says no new order was placed.
3. On **3. Many customers**, press **Run one trigger for every customer**. 4000 deliveries arrive, 2000 orders are stored and 2000 duplicates are refused.
4. On **2. Run log and chaos**, press **Fire with late fill**. On **4. Reconcile and backtest**, press **Repair with adjusting entry**. The mismatch clears.
5. On the same screen, press **Run backtest** to compare the rule with holding the asset.

## Screens

| Screen | What it does |
|---|---|
| Rule builder | Build, edit, switch on or off and delete rules, from a template or from blank |
| Run log and chaos | Step the price feed or fire a rule with a chosen fault, then read orders, attempts and the event log |
| Many customers | Send one trigger twice for 100, 500 or 2000 customers |
| Reconcile and backtest | Compare ledger and exchange balances, repair a missed fill and backtest a rule |

## Why it is built this way

- **A replayed trigger returns the first order.** Each order has a key built from the rule and the price step, plus a trigger id for a hand firing, and MongoDB holds a unique index on it. The limit: pressing a fire button again places a new order, and a replay is refused once the rule is deleted.
- **A retry after a timeout reuses that key.** The simulated exchange keeps one order per key, so the retry gets the order it already has. The limit: a real exchange would need to do the same. In this simulation only a first attempt can time out.
- **A repair adds ledger entries.** A missed fill is corrected by new adjusting rows, and the repair leaves earlier rows as they were. The limit: the application works this way, but the database itself does not stop an edit, and **Reset session** clears the ledger.
- **The form and the API share one rule checker.** The browser imports the same module the server runs. The limit: it checks the shape and ranges of a rule, not whether the rule is a good idea.

![The reconcile screen with a missed fill to repair](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rule-run-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[Express API]
  B -.shared rule checker.-> R[Rule engine]
  A --> R
  A --> S[Orders, retries, reconcile]
  S --> X[Simulated exchange]
  S --> M[(MongoDB)]
  X --> M
  A --> P[MCP endpoint]
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript |
| Page | React 18, built with Vite |
| API | Express on Node 22 |
| Database | MongoDB, official driver |
| Tests | Vitest, Supertest, Playwright |

## Run it

Needs Node 22 and a MongoDB server. The server drops its database, `rule_run_desk` unless `MONGO_DB` says otherwise, when it starts, unless `MONGO_RESET` is `0`.

```sh
export MONGO_URL=mongodb://127.0.0.1:27017
npm ci
npm run test:unit
npm run build && npm start   # http://localhost:8080
```

## Technical details

- **Engine:** rule checking, rule evaluation, the backtest and a seeded price feed live in `server/engine/`.
- **Faults:** orders 2, 4, 6 and 8 of a session are scheduled for a reject, timeout, late fill and double reply unless you choose the fault. An order the balance cannot cover is rejected instead. Retry waits are recorded, not slept.
- **Sessions:** the page sends a session id, and data is kept apart by it. The session record is set to expire after two idle hours, and a periodic sweep removes what it left. A session holds up to 30 rules and 300 run log orders.
- **MCP:** `POST /mcp` lists orders, fetches one and reports reconciliation. It offers no tool that places an order.
- **Many customers:** this writes order records only, in one server process. Nothing goes to the simulated exchange.
- **Tests:** unit tests for the engine, API tests against a real MongoDB, and browser tests in `e2e/` that include a 390 px width.
- **Not included:** sign-in, a real exchange, fees, partial fills and order books.
