# Rule run desk

A small trading-rule engine on paper money that makes one promise: a rule fires once, an order is placed once, and what the simulated exchange says matches what the platform recorded.

**Live demo:** https://coinrule-demo.demo.tanglement.ai (paper trading only, not investment advice; all data is synthetic)

Independent portfolio demo built for Coinrule; not affiliated with Coinrule and not their product.

## What it is

Three screens, one repeatable path of about 3 minutes (the page has a "Try this" box):

1. **Rule builder.** IF a condition (price change over a window, an RSI threshold, every N candles, share of the portfolio) THEN buy or sell an amount. A template picker, live validation (the same validator runs in the browser and on the server), enable and disable. Rules are saved in MongoDB, per visitor session.
2. **Run log with chaos controls.** A seeded price feed triggers rules. Each firing becomes an order intent with an idempotency key and is sent to a simulated exchange. Buttons: Fire now, Fire with exchange timeout, Fire with late fill, Fire with reject, Fire with double reply, Duplicate trigger. The log shows retry with backoff, the same order coming back for the same key, and a dead-letter state with a Repair that re-sends once.
3. **Reconcile and backtest.** The append-only platform ledger against the exchange balances. A mismatch is repaired by appending an adjusting entry, never by editing a row. A backtest chart compares the rule with buy-and-hold on the same synthetic candles.

Everything is synthetic: two invented assets (Nimbus, Quartzel) with seeded random-walk candles that carry scripted dips and rallies, five seeded rules (dip buy, take profit, daily DCA, stop loss, rebalance), and an exchange simulator with a fixed failure schedule (orders 2, 4, 6 and 8 of a session reject, time out, fill late and answer twice). No real exchange, funds, credentials or customers.

**Where AI is used: nowhere.** No model is called. Tested code decides when a rule fires, whether a trigger is a duplicate, when to retry and when to dead-letter, and what a repair writes. The page says so, and its tier chip reads "Rules engine (no model)".

## Why this fits Coinrule

Coinrule runs automated trading rules for customers across many exchanges. The failure that costs customers money is not a bad chart; it is a rule that fires twice, an order sent twice after a timeout, or a platform record that disagrees with the exchange after a late fill. The Senior Full-Stack Engineer posting asks for React, Node, Express and MongoDB, REST APIs, CI, clean testable code, and scaling the platform to more customers and more complex scenarios. This demo is that stack on that problem: an outbox with idempotency keys, retry with backoff, a dead-letter queue with an explicit repair, and a reconciliation that fixes differences by appending entries. It also exposes a read-only MCP tool over the run log, since Coinrule offers assistants access over MCP. It is a model built from the public product description; it is not Coinrule's design and it does not claim to know their internals.

## Technical details

- **Stack:** TypeScript, React 18 + Vite (web/), Node 22 + Express 4 (server/), MongoDB 7 via the official driver. Tests: Vitest (engine), Supertest (API against a real MongoDB), Playwright (the three screens). Lint is `tsc --noEmit` in strict mode.
- **Engine** (`server/engine/`): a seeded PRNG and candle generator, rule validation and evaluation (price change, RSI, interval, allocation, cooldown), the backtester, and the exchange schedule and backoff constants. Pure functions with no I/O.
- **Service** (`server/service.ts`): the outbox. Creating an intent is guarded by a unique index on the idempotency key `ruleId:candle[:triggerId]`, so a duplicate trigger returns the existing order. The simulated exchange also dedupes on that key as its client order id, so a retry after a timeout returns the one exchange order. A fill is applied through unique ledger entry ids, so a duplicate fill report is ignored. Backoff (500, 1000, 2000 ms) is recorded on a virtual clock and is not slept.
- **Ledger:** append-only, each row carries a short hash chained to the previous one. Reconcile compares ledger balances with exchange balances per account and lists exchange fills that never reached the ledger. Repair appends two adjusting entries (asset and PUSD), and a second repair is refused.
- **State:** every visitor session (an id kept in sessionStorage) gets its own seeded rules, ledger, exchange and log; sessions expire after two hours, and Reset restores the seed. A per-session mutex serialises operations.
- **API:** `GET /health`, `GET /api/state`, `POST /api/rules`, `POST /api/rules/:id/fire`, `POST /api/triggers/replay`, `POST /api/feed/step`, `POST /api/orders/:id/repair`, `POST /api/orders/:id/deliver-fill`, `GET /api/reconcile`, `POST /api/reconcile/repair`, `POST /api/backtest`, and `POST /mcp` (JSON-RPC: `list_orders`, `get_order`, `reconcile_status`, all read-only).
- **Deploy:** one container (arm64-buildable, non-root, `$PORT`, read-only root filesystem). MongoDB runs inside it, its data directory is rebuilt on every start (`DATA_DIR=/data`), and the seed is created on first request of a session. `ci-services` lists `mongo` so the CI job starts a MongoDB for the tests.

## Run it

```bash
docker run -d -p 27017:27017 mongo:7
export MONGO_URL=mongodb://127.0.0.1:27017
npm ci
npm test            # Vitest, then Playwright (builds the app first)
npm run build && npm start   # http://127.0.0.1:8080
```

## Limits

Prices and balances are synthetic, so the backtest says nothing about any real market. There is one simulated exchange with one failure schedule. Fees, partial fills, order books and leverage are not modelled. Rule conditions are the four kinds above, not Coinrule's full rule set.

Independent portfolio demo built for Coinrule; not affiliated with Coinrule and not their product.
