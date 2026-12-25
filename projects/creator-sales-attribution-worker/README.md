# Creator commission: who earned this sale, and why

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://creator-sales-attribution-worker-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A brand pays creators a share of the sales their codes and links bring in. When a creator asks "why was I
not paid for that order?", someone has to answer. This service takes sales and refunds from a store, works
out who earned each one and keeps a readable history for each order.

**Live demo: [creator-sales-attribution-worker-demo.tanglement.dev](https://creator-sales-attribution-worker-demo.tanglement.dev)**

The campaigns, creators and orders are invented.

![The commission page with sales, creators and set-aside orders](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/creator-sales-attribution-worker/docs/main.webp)

## Try it

1. Press **Reset**, then **Send a day of sales**. The line under the buttons reads 33 events queued, 4 repeats ignored, 1 rejected. Within about 20 seconds **Set aside** reads 4 and **Orders paid twice** reads 0.
2. Under **Orders (set aside first)**, click ORD-1028. **Order history** shows four attempts and the reason: the creator has no commission rate for that campaign.
3. Press **Add the missing rate**, then **Replay set-aside events**. **Set aside** drops to 1, and the history ends with the commission and how it was worked out. The one left has an amount sent as text.
4. Press **Kill the worker mid-job**, then **Send a day of sales**. A line says the worker was killed. Press the order number in it: a new worker process took the job over and the order was credited once.

## What it does

| Part | What it does |
|---|---|
| Send a day of sales | Sends a batch of invented sales, refunds and repeats to the service |
| Owed to creators | Orders, earnings, refunds and balance for creators who have been credited |
| Orders (set aside first) | Status, sale amount, creator and commission, for up to 80 orders |
| Order history | The first 60 lines of what happened to one order |

## Why it is built this way

- **An accepted event has a job.** The event and its job are saved in one transaction. The limit: a job that crashes the worker on each run is taken again each time its claim expires.
- **A dead worker does not keep a job.** A claim is committed on its own with a time limit of 4 seconds, and `for update skip locked` keeps two workers from claiming one row together. The limit: a slow worker can also be taken over.
- **Money and history are saved together.** The ledger entry, job state and history line share a transaction, and one order can hold one credit and one reversal. The limit: once an order has a credit, a second sale event for it adds no money.
- **The crediting rules are plain functions.** Events and facts go in and a decision comes out with its reason in words. The limit: a refund takes back commission only after the order has been credited, with no partial refunds.

![The history of an order whose worker was killed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/creator-sales-attribution-worker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Store events] -->|POST /api/events| A[Web server]
  A --> Q[(PostgreSQL: events and jobs)]
  W[Worker process] -->|claim| Q
  W --> D[decide: crediting rules]
  W --> L[(Ledger and history)]
  B[Browser page] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server and worker | TypeScript on Node 22, run without a build step |
| Data | PostgreSQL through `pg` |
| Page | A plain HTML page with its script inline |
| Tests | The test runner built into Node |

## Run it

Tried on Node 22; the manifest asks for 22.18 or newer. It needs an empty PostgreSQL database. The tests clear its tables.

```bash
export DATABASE_URL=postgresql://user:password@localhost:5432/dbname
npm ci
npm run typecheck
npm test
sh start.sh
```

Open http://localhost:8080. The script runs the web server and restarts the worker when it stops.

## Technical details

- **Rules:** a creator's code wins over a link click, and a link click counts for 7 days.
- **Retries:** an event that cannot be credited yet waits 1.5, 3 and then 6 seconds. A takeover counts as a try. A refund that arrives before its sale waits the same way.
- **Money:** whole cents, rounded once for each sale.
- **Privacy:** there is no sign-in. Visitors share one database, anyone can press **Reset**. Send no real data.
- **Limits:** 8 sample batches before a reset, and `/api/events` refuses a very large body.
- **Container:** the `Dockerfile` starts its own PostgreSQL unless `DATABASE_URL` is set.
- **Tests:** the rules, and against a real PostgreSQL: repeats, a worker failing before commit, two claims at once, set aside and replay, and the API.
- **Not included:** store signature checks, payment to creators and schema migrations.
