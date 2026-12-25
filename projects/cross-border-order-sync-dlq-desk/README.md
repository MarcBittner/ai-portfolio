# Cross-Border Order Sync Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cross-border-order-sync-dlq-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

An online shop sends its orders to carriers in other countries. Carriers time out, say "try
later", or book a parcel and then lose the reply. This app shows how to book each order once,
keep the failed ones in view, and keep tracking right when updates arrive in the wrong order.

**Live demo: [cross-border-order-sync-dlq-desk-demo.tanglement.ai](https://cross-border-order-sync-dlq-desk-demo.tanglement.ai)**

All orders, carriers and tracking updates are invented.

![Five orders after the worker ran: three booked and two in the dead-letter queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-border-order-sync-dlq-desk/docs/main.webp)

## Try it

1. Press **1. Receive 5 orders**. Five jobs appear, each marked **pending**.
2. Press **2. Re-send order SO-1001**. The page says nothing was queued twice, and **Duplicate webhooks absorbed** goes up by one.
3. Press **3. Run the worker**. Three orders are booked. SO-1004 gives up after five attempts, and SO-1005 is refused at once for a bad customs code. **Attempt log** shows each try and wait.
4. Under **Dead-letter queue**, leave **HS code for replay** at `6109.10` and press the replay button of SO-1005. It is booked. Replaying SO-1004 fails again, because its carrier stays down.
5. Press **4. Send tracking events**. Updates arrive late, out of order and one twice. SO-1001 ends as **delivered**, with three events in order.

## What it does

| Part | What it does |
|---|---|
| Order queue | Each job with its state, number of attempts, and booking number, last error or "waiting" |
| Dead-letter queue | Orders that failed for good, with the reason and a replay button |
| Attempt log | Each carrier reply, with the job and the time on a virtual clock |
| Tracking documents | Status and events of a shipment, in order |
| Event rollup | Event counts. An unknown shipment counts as `steady` |

## Why it is built this way

- **One key makes one job.** The sender puts an `Idempotency-Key` on each order, and the app looks it up before it creates a job. The limit: the key is trusted. The same order with a new key becomes a new job.
- **A lost reply does not book twice.** The same key goes to the carrier on each retry, so the carrier returns the first booking. This holds only if the carrier honours the key, as the simulated ones do.
- **Hopeless errors are not retried.** An overload or timeout is retried after 2, 4, 8 and 16 seconds. A customs code that a carrier refuses goes straight to the dead-letter queue. The carrier's reply decides which kind it is, so a wrong reply is treated wrongly.
- **A late update does not turn the status back.** Events are sorted by the carrier's sequence number, and the highest one sets the status. If the carrier numbers its events wrongly, the status is wrong too.

![The attempt log with waits that double, and the two failed orders waiting for a replay](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-border-order-sync-dlq-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|orders with a key| A[Express API]
  A --> Q[Job queue in memory]
  Q --> W[Worker on a virtual clock]
  W -->|same key on each try| C[Simulated carriers]
  C -->|overload or timeout| Q
  C -->|refused code or fifth failure| D[Dead-letter queue]
  D -->|replay| Q
  A --> T[Tracking documents]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, Node 22, Express |
| Screen | React 18, Vite 5 |
| Data | In memory, one copy per page load |
| Tests | The Node test runner |

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Virtual clock:** the worker jumps to the next due time, so 30 seconds of waiting pass at once. Attempts still run in time order.
- **Data:** five sample orders in `src/engine.ts`. Each page load gets its own state, chosen by an `x-session` header. The server keeps 200 of these and drops the oldest. A restart clears them.
- **Labels on the page:** headings such as "PostgreSQL role" say what a full system would use there. No database or cloud service is called.
- **Duplicate events:** an event id is remembered until **Reset**, a restart or the 200-session limit clears the state. The same id on another shipment is dropped too.
- **Replay:** it resets the attempt count and can carry a corrected customs code. Only a dead job can be replayed.
- **Customs check:** one simulated carrier checks the code, and only its shape: four digits, a dot and two digits.
- **Privacy:** the sample orders hold no names or addresses. The session header is not a sign-in.
- **Tests:** they cover repeated webhooks, retries, the lost reply, the attempt limit, replay and tracking order.
- **Not included:** sign-in, webhook signatures, real carriers and a lasting store.
