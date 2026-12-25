# Releasing a payment service without hurting payouts

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://trader-payout-release-incident-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
![Node 22](https://img.shields.io/badge/Node_22-339933)
![React 19](https://img.shields.io/badge/React_19-149ECA)
![PGlite](https://img.shields.io/badge/PGlite-4169E1)

A bad release in a payment service leaves people unpaid. This demo sends a new build a
share of payouts, rolls it back when they fail, and walks through the incident that follows.

**Live demo: [trader-payout-release-incident-desk.demo.tanglement.ai](https://trader-payout-release-incident-desk.demo.tanglement.ai)**

The traders, money and gateway are invented and live in memory.

![A defective canary with the alert paging](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trader-payout-release-incident-desk/docs/main.webp)

## Try it

1. Press **Start canary v2 (defective)**, then **Send 10 payouts**. Three of the ten go to the new build and fail. **Live state** shows the success rate and any page.
2. Press **Run the release gate**. It sees the failures, rolls the build back and moves its unpaid payouts to the old one.
3. Press **Wait 60 seconds, dispatch**, then **Resolve and write the postmortem**. With the queue empty, no canary running and the ledger checks passing, an open incident closes and its timings appear.
4. Press **Start canary v3 (healthy)**, then **Send 10 payouts** and **Run the release gate** under step 3 on the page. The healthy build takes all payouts.
5. Press **Casey requests a payout**, which is refused (that button sends no key, so the error asks for one). **Send $200 twice with one key** makes one payout while the balance covers it.

The demo is shared. If others have used it, build numbers differ from the button labels, one bad batch may not be enough to page, and the paying account can run out of money.

## What it does

| Part | What it does |
|---|---|
| Live state | Stable build, canary, success rate, queue and alert |
| Incident | A runbook that ticks off, dead letter replay and a postmortem |
| Payout correctness underneath | Onboarding gate, repeated keys and balances |
| What you can see | Ledger checks, request logs and release history |

## Why it is built this way

- **A gate decides on the canary's own deliveries.** It waits for three attempts, then promotes at 99% success or better and rolls back below that. It acts when you press the button, not on a timer.
- **Rollback also moves work.** Unpaid payouts given to the bad build are handed to the stable one. Payouts already paid stay as they are.
- **The page fires on burn rate.** It opens an incident at 14.4 times the error budget of a 99% objective. The rate covers all deliveries since the server started, not a recent window.
- **Money and message are written together.** The payout, its two ledger lines and its outbox row share one database transaction. The gateway here is a stand-in inside the same process.

![The runbook and postmortem after a rollback](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trader-payout-release-incident-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[React page] --> Server[Node server]
  Server --> Service[Payout service]
  Service --> DB[PostgreSQL in process]
  DB --> Outbox[Outbox rows]
  Outbox --> Dispatch[Dispatcher]
  Dispatch --> Gateway[Stand-in gateway]
  Dispatch --> Alerts[Burn rate and incident]
  Service --> Gate[Release gate]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript |
| Server | The Node `http` module on Node 22 |
| Database | PostgreSQL through PGlite, inside the server process |
| Page | React, bundled with esbuild |
| Tests | The Node test runner |

## Run it

Needs Node 22.18 or newer.

```bash
npm install
npm run typecheck
npm test
npm run build
npm start
```

Open http://localhost:8080. Set `PORT` to change the port.

## Technical details

- **Retries.** A failed delivery is retried after 10 and then 20 seconds of a logical clock. The third failure parks it as a dead letter until **Replay dead letters**.
- **Repeats.** A repeated key with a different amount is refused.
- **Postmortem.** Its lost payouts figure is a fixed zero, not a measurement. The stand-in gateway records each payout id once, so the duplicate figure cannot show a double payment.
- **Operations.** Requests the app handles are answered with a request id, and `/metrics` serves Prometheus text.
- **Tests.** They cover onboarding, repeated keys, concurrent requests, outages, lost acknowledgements, the canary gate and incidents.
- **Not included.** Sign-in, identity checks, a real gateway, more than one server and a daily limit per account.
