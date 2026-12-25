# Shop orders posted to the accounting ledger

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://order-ledger-sync.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-239120)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![SQL Server](https://img.shields.io/badge/SQL%20Server-CC2927)
![Angular](https://img.shields.io/badge/Angular-DD0031)

A shop's sales must reach the accounting system, even when a call fails.
This app saves the order first, posts it in the background with retries,
and shows mismatches.

**Live demo: [order-ledger-sync.demo.tanglement.ai](https://order-ledger-sync.demo.tanglement.ai)**

The products and orders are invented, and the accounting system (ERP) is simulated.

![The shop form, the buttons that break the ERP, and posted orders](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-erp-ledger-sync/docs/main.webp)

## Try it

1. Type 1 in a **Qty** box and press **Place order**. The order turns from Pending to Posted, and a ledger entry appears.
2. Press **Resend same request**. A message confirms it.
3. Press **ERP outage on**, press **Place order** twice, then **ERP back** within a few seconds. Each order posts at its next retry. If you wait about 30 seconds, they are set aside as DeadLetter, and **Repair** queues them again.
4. Once the orders show Posted, press **Delete newest ERP journal**. Under Reconciliation a MissingInErp line appears. Press **Repair** and the order is posted again.
5. Press **Send sample order webhook**, **Replay same webhook** and **Send with bad signature**. The results are HTTP 201, 200 and 401.

## What it does

| Part | What it does |
|---|---|
| Shop | Takes an order for up to five sample products and reduces their stock |
| Break the ERP | Buttons for an outage, failed posts, a lost reply, and edits inside the simulated ledger |
| Shop webhook | Sends sample Shopify orders |
| Orders | Latest orders with sync state, attempt count and last error |
| ERP ledger | Sale and adjustment entries with debits and credits |
| Reconciliation | Compares orders with the ledger; **Repair** shows when demo buttons are on |
| JD Edwards F0911 batch | The ledger lines mapped to that system's import columns, also as CSV |

## Why it is built this way

- **The order and its posting job are saved together.** Order, lines, stock change and outbox row are written in one step (a SQL Server transaction). A background worker calls the ERP later. The limit: the default store is in memory, so a restart loses both.
- **The same request sent again does not make a second order.** The caller sends an `Idempotency-Key`, and repeating the same request with it returns the saved order. The limit: a new key makes a new order, even for the same items.
- **A lost reply does not post a second sale entry.** The ledger looks up the order reference before writing a sale, and SQL Server also has a unique index on it. The limit: the accounting system must support that lookup.
- **Repair adds to the ledger instead of editing it.** A posted order with a wrong amount gets an adjusting entry, and a missing or set-aside order goes back to the queue. The limit: other kinds of finding are reported, not repaired.

![A reconciliation finding with the Repair button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-erp-ledger-sync/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Angular page] --> A[ASP.NET Core API]
  S[Shopify-style webhook] -->|HMAC signature| A
  A --> D[(Orders and outbox: memory or SQL Server)]
  W[Background worker] -->|claims due rows| D
  W --> E[Simulated ERP ledger]
  A --> R[Reconciliation] --> E
  R --> D
```

## Stack

| Layer | Choice |
|---|---|
| API and worker | C#, ASP.NET Core minimal API on .NET 8, `BackgroundService` |
| Shared posting rules | A library for `netstandard2.0` and `net48` |
| Data | SQL Server through stored procedures, or an in-memory store |
| Front end | Angular and TypeScript |
| Tests | xUnit |

## Run it

Needs .NET 8 SDK and Node 22. Then open http://localhost:5000.

```bash
cd projects/order-erp-ledger-sync
cd web
npm ci
npm run build
cd ..
dotnet test tests/OrderLedger.Tests
dotnet run --project src/OrderLedger.Api -- --webroot ../../web/dist/web/browser
```

## Technical details

- **SQL Server:** set `Store:Kind` to `sqlserver` and `ConnectionStrings:Sql` to the connection string (in environment variables, write `__` for `:`). The schema is applied at start unless `Db:Migrate` is false.
- **Privacy:** there is no sign-in. Whoever can reach the app can place orders and read them. Do not enter real customer data.
- **Demo buttons:** by default on when `Store:Kind` is unset or `memory`. `Demo:Enabled` overrides this.
- **Webhook:** with demo buttons on and no `Shopify:WebhookSecret`, the app uses a secret published in the code.
- **Retries:** by default, after a failed post the worker waits 2, 4, 8 and 16 seconds. The fifth failure sets the order aside.
- **Money:** integer cents, with 8.25% tax rounded half up.
- **Limits:** 1 to 20 lines per order, quantity 1 to 1000. The memory store holds at most 400 orders. Each client address gets 120 writes and 600 API reads per one-minute window by default. A webhook body is at most 256 KB.
- **Tests:** SQL Server cases run when `ORDERLEDGER_SQL` is set; without it, outside CI, they return early and still count as passed.
- **Not included:** a real ERP, Shopify store or JD Edwards connection.
