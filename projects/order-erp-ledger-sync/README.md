# Order to ERP ledger sync

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/order-erp-ledger-sync-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/order-erp-ledger-sync-ci.yml)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![C#](https://img.shields.io/badge/C%23-12-239120?logo=csharp&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![SQL Server](https://img.shields.io/badge/SQL%20Server-2022%20%7C%202025-CC2927?logo=microsoftsqlserver&logoColor=white)](https://www.microsoft.com/sql-server)
[![Angular](https://img.shields.io/badge/Angular-20-DD0031?logo=angular&logoColor=white)](https://angular.dev/)
[![License](https://img.shields.io/github/license/MarcBittner/ai-portfolio)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Live demo](https://img.shields.io/badge/Live%20demo-open-2ea44f)](https://order-ledger-sync.demo.tanglement.ai)
[![Code](https://img.shields.io/badge/Code-GitHub-181717?logo=github)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/order-erp-ledger-sync)

**Live demo:** https://order-ledger-sync.demo.tanglement.ai · **Code:** https://github.com/MarcBittner/ai-portfolio/tree/main/projects/order-erp-ledger-sync

A small online shop saves orders in SQL Server. A background worker posts each one to a financial ledger. Break the ERP on purpose and see what a real integration has to survive: outages, lost replies, duplicate requests and a ledger that drifts from the shop.

Orders also arrive as signed Shopify webhooks, and posted journals export as a JD Edwards F0911 batch.

## Try it in two minutes

1. Place an order. It goes Pending, then Posted, and a balanced journal lands in the ledger.
2. Press **Resend same request**. The `Idempotency-Key` returns the same order. No second order, no second journal.
3. Press **ERP outage on** and place two orders. They save at once and wait. Attempts and backoff climb. After 5 failures an order goes to dead-letter. Press **ERP back** and they post.
4. Press **Lose next reply** and place an order. The ERP wrote the journal but the answer never came. The retry returns the existing journal, so nothing posts twice.
5. In **Shop webhook**, press **Send sample order webhook**. A signed Shopify `orders/create` payload is verified and becomes an order. **Replay** returns the same order. **Bad signature** gets a 401.
6. Open **JD Edwards F0911 batch** to see each journal as general-ledger rows.
7. Press **Delete newest ERP journal** or **Change newest ERP amount**. **Reconciliation** names the order and the difference. **Repair** posts a missing journal again, or corrects a wrong one with an adjusting journal.

## Design

- **No lost orders.** The order and the to-do item for the ledger are saved together or not at all.
- **No duplicate orders.** Sending the same request twice gives back the same order.
- **No double posting.** A retry after a lost reply finds the journal already there.
- **A ledger you can trust.** The database refuses a journal that does not balance, and refuses edits to a posted one. Mistakes are corrected with a new entry.
- **Money is whole cents.** Tax is 8.25%, half a cent rounds up.
- **Easy on the database.** It is asked for work only when there is some, however many people are watching.

## Performance: outbox claim query

The worker asks the database which orders are due. With 200,000 outbox rows and 40 pending, average of 50 runs on SQL Server 2022:

| | logical reads | avg ms | plan |
|---|---:|---:|---|
| no index on due rows | 1,622 | 22.58 | Clustered Index Scan, Sort |
| filtered index `IX_Outbox_Due` | 2 | 0.65 | Index Seek, Top |

The index holds only unfinished rows, so it stays small as posted rows pile up. `PerfTests` fails if the seek or the 100x drop goes away, and CI writes the table to the job summary.

## Performance: .NET hot paths

BenchmarkDotNet 0.14.0 with `--job short` (3 iterations, wide error bars) on an AMD Ryzen 9 5950X, Ubuntu 24.04, .NET SDK 8.0.428. The raw output is in the repository.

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

## Run it

```
# no database needed: in-memory store
cd web && npm ci && npm run build && cp -r dist/web/browser ../src/OrderLedger.Api/wwwroot && cd ..
dotnet run --project src/OrderLedger.Api

# SQL Server
docker run -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD='Your-Passw0rd!' -p 1433:1433 mcr.microsoft.com/mssql/server:2022-latest
Store__Kind=sqlserver Demo__Enabled=true ConnectionStrings__Sql='Server=localhost,1433;Database=master;User Id=sa;Password=Your-Passw0rd!;TrustServerCertificate=True' dotnet run --project src/OrderLedger.Api

# tests (the SQL Server tests run when ORDERLEDGER_SQL is set)
ORDERLEDGER_SQL='Server=localhost,1433;Database=master;User Id=sa;Password=Your-Passw0rd!;TrustServerCertificate=True' dotnet test tests/OrderLedger.Tests

# or as a container
docker build -t order-ledger . && docker run -p 8080:8080 order-ledger
```

## What the live demo uses

- **Database:** Microsoft SQL Server 2025, a free database at MonsterASP.NET.
- **App:** a Docker container on an Oracle Cloud server.
- **Check it:** [`/api/status`](https://order-ledger-sync.demo.tanglement.ai/api/status) reports `"store":"sqlserver"`.

The free database has no uptime guarantee and no backups. It holds made-up data only.

## Technical details

**Layout**

- `src/OrderLedger.Api`: ASP.NET Core 8 minimal API, `BackgroundService` worker, SQL Server and in-memory stores that pass the same contract tests.
- `src/OrderLedger.Contracts`: `netstandard2.0` and `net48` library with money, posting rules, webhook signing and the JD Edwards mapping. `tests/OrderLedger.Framework.Smoke` runs it on .NET Framework 4.8 in the Windows CI job.
- `src/OrderLedger.Api/Db`: schema, triggers and stored procedures, applied at start (`Db:Migrate=false` turns that off).
- `web/`: Angular 20, standalone component, signals, `OnPush`.
- `docs/REPOSITORY.md`: moving from TFVC to Git.

**Transactions and ledger**

- `usp_PlaceOrder` commits order, lines, stock and outbox row in one transaction. The ERP is never called inside it. The idempotency key is checked under `UPDLOCK, HOLDLOCK` with a binary collation; reuse with a different body is 409.
- `usp_ClaimDue` uses `UPDLOCK, READPAST` and a lease, so parallel workers do not collide and a crashed worker's rows come back. Delivery is at-least-once; `usp_PostJournal` is idempotent on `ExternalRef` (filtered unique index).
- Triggers reject unbalanced journals and any update or delete of a posted one. Only the demo fault and reset procedures lift this. Repair of a wrong amount calls `usp_PostAdjustment`.
- Retries back off 2, 4, 8, 16 seconds; the fifth failure dead-letters.

**Database load**

- The worker sleeps until a write wakes it or the next row is due, with a 60 s fallback.
- All reads come from one cached snapshot (`usp_Snapshot`, one round trip), refreshed after a write or after 5 s.
- `SqlClient` retry logic covers deadlocks and transient faults; commands time out at 15 s.

**Security**

- Webhook: `X-Shopify-Hmac-Sha256` over the raw body, constant-time compare, 256 KB limit. A replay is harmless because the signed order id is the idempotency key. Keys starting `shopify-` are reserved. The public demo uses a published secret because its sample button signs with it.
- Demo controls (faults, drift, repair, reset, sample webhook) are anonymous, so they exist only with `Demo:Enabled=true` (the default for the in-memory store only). With it off, the webhook is disabled until `Shopify:WebhookSecret` is set.
- CSP without inline allowances, HSTS, per-client rate limits (120 writes, 600 reads a minute), errors as problem details.
- Everything goes through stored procedures, so the app can run with an EXECUTE-only login (`deploy/sql/least-privilege.sql`, tested in CI). The demo database has a single owner login, so it does not use this.

**JD Edwards**

`/api/jde/f0911` and `.csv` map journals to F0911Z1 rows: document type `JE`, ledger `AA`, Julian dates, `business unit.object` accounts (1200 to 100.1200), credits negative. An unmapped account fails the batch. Not loaded into a live JD Edwards system.

**Endpoints**

`GET /health`, `/api/dashboard`, `/api/status`, `/api/products`, `/api/orders`, `/api/orders/{id}`, `/api/ledger`, `/api/reconciliation`, `/api/jde/f0911[.csv]`; `POST /api/orders` (`Idempotency-Key` required), `/api/webhooks/shopify/orders-create`. Demo only: `POST /api/webhooks/shopify/sample`, `/api/sync/run`, `/api/reconciliation/repair`, `/api/erp/{outage,fail-next,lose-reply,drift}`, `/api/demo/reset`.

**CI**

Build with warnings as errors, tests against a SQL Server 2022 container, Angular build, Docker build, .NET Framework 4.8 on Windows, NuGet and npm audits, Trivy (secrets, dependencies, misconfiguration, image), CodeQL (C# and TypeScript).

**Other deployment targets (written, not run in production)**

- Windows and IIS: `deploy/onprem/deploy-iis.ps1`. CI runs its publish step.
- Linux and systemd: `deploy/onprem/deploy-systemd.sh`.
- Azure: `scripts/deploy-azure.sh` and `infra/main.bicep`. Nothing is hosted on Azure.

The ERP is simulated in the same process. The demo holds at most 400 orders; reset clears it.
