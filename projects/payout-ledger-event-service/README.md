# Trader payouts: pay once, even when things fail

[![Live demo: off](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/payout-ledger-event-service)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![PGlite](https://img.shields.io/badge/PGlite-4169E1)](https://pglite.dev/)

Paying traders goes wrong in familiar ways: a request sent twice, two requests at the same
moment, a payment gateway that is down. This app shows a small payout service meeting
each of these, with a ledger you can check.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/payout-ledger-event-service)**

All traders and money are invented.

![Accounts, a repeated request and a race between ten payouts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payout-ledger-event-service/docs/main.webp)

## Try it

Start the app (see Run it), open the page, then:

1. Press **Casey requests a $10 payout**: refused. Press **Advance Casey's onboarding** twice and request again: now refused for lack of balance.
2. Press **Send $200 twice with one key**. The second answer is the first payout.
3. Press **Race, safe path**. Ten $20 payouts hit a balance of $50 and two are accepted. Restart the app and press **Race, naive path**: all ten are accepted and the balance goes below zero.
4. Press **Gateway down**, then **Dispatch once** and **Wait 60 seconds** in turn until you have dispatched three times. The payouts are set aside as dead. Press **Gateway up**, then **Replay dead letters, dispatch**.
5. Press **Show metrics, trace and checks**.

## What it does

- **Accounts and onboarding:** three traders, their status and balance.
- **Same request twice:** one key sent twice.
- **Ten requests at the same instant:** the safe and naive paths side by side.
- **Gateway outage and recovery:** the outbox, retries, dead letters and replay.
- **Metrics, trace and invariants:** delivery success against a 99% target, burn rate, events and four checks.

## Why it is built this way

- **A payout and its event are written together.** Two ledger lines, the payout row and the outbox row share one transaction. The code only inserts ledger lines; the database does not forbid changing them.
- **One key per account pays once.** On the safe path, the same `Idempotency-Key` returns the earlier payout, and the same key with another amount is refused.
- **The safe path checks and writes in one step.** The embedded database runs one transaction at a time. A shared database server would also need a lock on the account row.
- **Failed delivery is retried, then set aside.** The waits are 10 and 20 seconds on a simulated clock, and the third failure marks the payout stuck. Its money stays taken from the balance, and a replay sends it again.

![The outbox and the ledger checks after an outage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payout-ledger-event-service/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] --> S[node:http server]
  S --> P[Payout service]
  P --> D[(PGlite: ledger, payouts, outbox)]
  P --> G[Simulated gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Web | One HTML page with an inline script |
| API | TypeScript run directly by Node, `node:http` |
| Data | PGlite, a database that runs inside the process |
| Tests | The Node test runner |

## Run it

Needs Node 22.18 or newer. No database server is needed.

```bash
npm ci
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Data:** kept in memory and seeded at each start with three accounts.
- **Gateway:** simulated. It remembers each payout id, so a second delivery after a lost acknowledgement is counted and not paid again. **Lose the next acknowledgement** shows this.
- **Limits:** one payout above $5,000 is refused. There is no total per day, despite the error text.
- **Checks:** the ledger sum and negative balances are computed from the ledger. The gateway check reads a simulator that records one payment per id by design, so it cannot fail here.
- **Routes:** accounts, payouts, race, gateway, dispatch, tick, replay of dead letters, outbox, metrics, trace and checks under `/api`, and `/health`.
- **Tests** cover onboarding, a repeated key, the two race paths, an outage with replay and a lost acknowledgement.
- **Not included:** sign-in, identity checks and a real gateway.
