# Order to ERP ledger sync

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/order-erp-ledger-sync-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/order-erp-ledger-sync-ci.yml)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![C#](https://img.shields.io/badge/C%23-12-239120?logo=csharp&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![SQL Server](https://img.shields.io/badge/SQL%20Server-2022%20%7C%202025-CC2927?logo=microsoftsqlserver&logoColor=white)](https://www.microsoft.com/sql-server)
[![Angular](https://img.shields.io/badge/Angular-20-DD0031?logo=angular&logoColor=white)](https://angular.dev/)
[![Live demo](https://img.shields.io/badge/Live%20demo-open-2ea44f)](https://order-ledger-sync.demo.tanglement.ai)

An online shop saves orders, and each one is posted to the accounting ledger, even when the accounting system fails.

**Live demo:** https://order-ledger-sync.demo.tanglement.ai (all data is made up)

## What it does

| Step | What happens |
|---|---|
| 1. Take the order | The order comes from the shop page or from Shopify, and is saved at once. |
| 2. Post it | A background job sends it to the ledger in the accounting system (ERP). |
| 3. Retry | If that fails, it tries again. After 5 failures it sets the order aside. |
| 4. Reconcile | Compares the shop with the ledger, names any difference and repairs it. |

What it guarantees:

- A saved order is never lost.
- Sending the same order twice creates it once.
- A retry never posts the same order twice.
- Every ledger entry balances. Posted entries are never edited, so mistakes get a correcting entry.

## Try the live demo

The ERP is simulated, so you can break it.

1. Press **Place order**. It goes from Pending to Posted, and a journal (ledger entry) appears.
2. Press **Resend same request**. You get the same order back.
3. Press **ERP outage on** and place two orders. They wait and retry. Press **ERP back** and they post. After 5 failures an order is set aside.
4. Press **Lose next reply** and place an order. The ERP saves it but never answers. The retry does not post it again.
5. Press **Send sample order webhook** to receive an order as Shopify sends it. **Replay same webhook** creates nothing new, and **Send with bad signature** is rejected.
6. Press **Delete newest ERP journal** or **Change newest ERP amount**. **Reconciliation** shows the difference, and **Repair** fixes it.
7. Open **JD Edwards F0911 batch** to see the entries in the format that accounting system imports.

## Run it locally

Needs the .NET 8 SDK and Node 22. Run these from `projects/order-erp-ledger-sync`, then open http://localhost:5000.

Without a database:

```bash
cd web && npm ci && npm run build && rm -rf ../src/OrderLedger.Api/wwwroot && cp -r dist/web/browser ../src/OrderLedger.Api/wwwroot && cd ..
dotnet run --project src/OrderLedger.Api
```

With SQL Server (needs Docker):

```bash
docker run -d -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD='Your-Passw0rd!' -p 1433:1433 mcr.microsoft.com/mssql/server:2022-CU16-ubuntu-22.04
export SQL='Server=localhost,1433;Database=master;User Id=sa;Password=Your-Passw0rd!;TrustServerCertificate=True'
Demo__Enabled=true Store__Kind=sqlserver ConnectionStrings__Sql="$SQL" dotnet run --project src/OrderLedger.Api
```

Tests (leave out `ORDERLEDGER_SQL` to skip the database tests):

```bash
ORDERLEDGER_SQL="$SQL" dotnet test tests/OrderLedger.Tests
```

As a container, on http://localhost:8080:

```bash
docker build -t order-ledger . && docker run -p 8080:8080 order-ledger
```

## Technical details

**Stack:** C# 12, ASP.NET Core 8, SQL Server, Angular 20. Money is integer cents; tax is 8.25%, rounded half-up.

<h3>Layout</h3>

- `src/OrderLedger.Api`: ASP.NET Core 8 minimal API, `BackgroundService` worker, SQL Server and in-memory stores that pass the same contract tests.
- `src/OrderLedger.Contracts`: `netstandard2.0` and `net48` library with money, posting rules, webhook signing and the JD Edwards mapping. `tests/OrderLedger.Framework.Smoke` runs it on .NET Framework 4.8 in the Windows CI job.
- `src/OrderLedger.Api/Db`: schema, triggers and stored procedures, applied at start (`Db:Migrate=false` turns that off).
- `web/`: Angular 20, standalone component, signals, `OnPush`.
- [`docs/REPOSITORY.md`](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/order-erp-ledger-sync/docs/REPOSITORY.md): moving from TFVC to Git.
- The ERP is simulated in the same process. The demo holds at most 400 orders; reset clears it.

<h3>Transactions and ledger</h3>

- `usp_PlaceOrder` commits order, lines, stock and outbox row in one transaction. The ERP is never called inside it. The idempotency key is checked under `UPDLOCK, HOLDLOCK` with a binary collation; reuse with a different body is 409.
- `usp_ClaimDue` uses `UPDLOCK, READPAST` and a lease, so parallel workers do not collide and a crashed worker's rows come back. Delivery is at-least-once; `usp_PostJournal` is idempotent on `ExternalRef` (filtered unique index).
- Triggers reject unbalanced journals and any update or delete of a posted one. Only the demo fault and reset procedures lift this. Repair of a wrong amount calls `usp_PostAdjustment`.
- Retries back off 2, 4, 8, 16 seconds; the fifth failure dead-letters.

<h3>Database load</h3>

- The worker sleeps until a write wakes it or the next row is due, with a 60 s fallback.
- All reads come from one cached snapshot (`usp_Snapshot`, one round trip), refreshed after a write or after 5 s.
- `SqlClient` retry logic covers deadlocks and transient faults; commands time out at 15 s.

<h3>Security</h3>

- Webhook: `X-Shopify-Hmac-Sha256` over the raw body, constant-time compare, 256 KB limit. A replay is harmless because the signed order id is the idempotency key. Keys starting `shopify-` are reserved. The public demo uses a published secret because its sample button signs with it.
- Demo controls (faults, drift, repair, reset, sample webhook) are anonymous, so they exist only with `Demo:Enabled=true` (the default for the in-memory store only). With it off, the webhook is disabled until `Shopify:WebhookSecret` is set.
- CSP without inline allowances, HSTS, per-client rate limits (120 writes, 600 reads a minute), errors as problem details.
- Everything goes through stored procedures, so the app can run with an EXECUTE-only login (`deploy/sql/least-privilege.sql`, tested in CI). The demo database has a single owner login, so it does not use this.

<h3>JD Edwards</h3>

`/api/jde/f0911` and `.csv` map journals to F0911Z1 rows: document type `JE`, ledger `AA`, Julian dates, `business unit.object` accounts (1200 to 100.1200), credits negative. An unmapped account fails the batch. Not loaded into a live JD Edwards system.

<h3>Endpoints</h3>

`GET /health`, `/api/dashboard`, `/api/status`, `/api/products`, `/api/orders`, `/api/orders/{id}`, `/api/ledger`, `/api/reconciliation`, `/api/jde/f0911[.csv]`; `POST /api/orders` (`Idempotency-Key` required), `/api/webhooks/shopify/orders-create`. Demo only: `POST /api/webhooks/shopify/sample`, `/api/sync/run`, `/api/reconciliation/repair`, `/api/erp/{outage,fail-next,lose-reply,drift}`, `/api/demo/reset`.

<h3>Outbox query performance</h3>

The worker asks the database which orders are due. With 200,000 outbox rows and 40 pending, average of 50 runs on SQL Server 2022:

| | logical reads | avg ms | plan |
|---|---:|---:|---|
| no index on due rows | 1,622 | 22.58 | Clustered Index Scan, Sort |
| filtered index `IX_Outbox_Due` | 2 | 0.65 | Index Seek, Top |

The index holds only unfinished rows, so it stays small as posted rows pile up. `PerfTests` fails if the seek or the 100x drop goes away, and CI writes the table to the job summary.

<h3>Benchmarks</h3>

BenchmarkDotNet 0.14.0 with `--job short` (3 iterations, wide error bars) on an AMD Ryzen 9 5950X, Ubuntu 24.04, .NET SDK 8.0.428. [Raw output](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/order-erp-ledger-sync/benchmarks/results.md).

| Benchmark | Mean | Allocated |
|---|---:|---:|
| `OrderMath.Tax` | 0.4 ns | 0 |
| Verify a webhook signature (HMAC-SHA256) | 1.9 us | 480 B |
| Build an F0911 batch from 1,000 journals | 502 us | 654 KB |
| Place 20 orders and post them, in memory | 19.9 us | 48 KB |

The F0911 batch allocates the most. These numbers were measured before adjusting entries were added.

```
dotnet run -c Release --project benchmarks/OrderLedger.Bench -- --filter '*'
```

<h3>Tests and CI</h3>

xUnit tests cover the order flow, webhooks, the JD Edwards mapping and the API. The SQL Server tests run when `ORDERLEDGER_SQL` is set.

CI runs:

- Build with warnings as errors, and tests against a SQL Server 2022 container.
- Angular and Docker builds.
- The shared library on .NET Framework 4.8 on Windows.
- NuGet and npm audits, Trivy (secrets, dependencies, misconfiguration, image) and CodeQL (C# and TypeScript).

<h3>Deploy</h3>

- Live demo: a Docker container on an Oracle Cloud server, with a free SQL Server 2025 database at MonsterASP.NET (no uptime guarantee, no backups). [`/api/status`](https://order-ledger-sync.demo.tanglement.ai/api/status) reports `"store":"sqlserver"`.
- Windows and IIS: `deploy/onprem/deploy-iis.ps1`. CI runs its publish step.
- Linux and systemd: `deploy/onprem/deploy-systemd.sh`. Not run in production.
- Azure: `scripts/deploy-azure.sh` and `infra/main.bicep`. Nothing is hosted on Azure.
