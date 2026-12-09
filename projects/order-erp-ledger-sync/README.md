# Order to ERP ledger sync

A small online shop that saves orders in **SQL Server** and posts each one to a financial ledger (a stand-in ERP) through a background worker. Break the ERP on purpose and watch what a real integration has to survive: outages, lost replies, duplicate requests, and a ledger that drifts out of step with the shop.

**Live demo:** https://order-ledger-sync.demo.tanglement.ai (open it, follow the five-step "Try this" box on the first screen)

Stack: ASP.NET Core 8 Web API (C#), T-SQL schema and stored procedures, Angular 18 front end, xUnit tests, GitHub Actions CI, Bicep for Azure App Service + Azure SQL.

## What you can do in two minutes

1. Place an order. It shows Pending, then Posted, and a balanced journal (receivable debit, revenue and sales-tax credits) lands in the ERP ledger.
2. Press **Resend same request**. The `Idempotency-Key` header makes the shop return the same order: no second order, no second journal, stock taken once.
3. Press **ERP outage on** and place two orders. They are saved at once and wait in the outbox. Attempts and backoff climb (2 s, 4 s, 8 s, capped at 30 s). After 5 failed attempts an order goes to the dead-letter state. **ERP back** and they post.
4. Press **Lose next reply** and place an order. The ERP writes the journal but the answer never arrives. The retry sends the same external reference and the ledger returns the existing journal. No double posting.
5. Press **Delete newest ERP journal** or **Change newest ERP amount**. **Reconciliation** names the order and the difference (`MissingInErp`, `AmountMismatch`, also `Stuck`, `Lagging`, `Orphan`, `Unbalanced`). **Repair** re-queues the affected orders.

## Why this fits an IT Lead Software Developer role on an e-commerce and ERP platform

| What the work needs | Where it is here |
|---|---|
| .NET Core, C#, Web API | `src/OrderLedger.Api`: minimal API, hosted `BackgroundService`, `TimeProvider` for testable time |
| SQL Server schema and stored procedures | `Db/001_schema.sql`, `Db/002_procs.sql`: constraints, filtered index, sequence, `usp_PlaceOrder`, `usp_ClaimDue`, `usp_PostJournal` and more, applied on start by `DbBootstrap` |
| E-commerce integration | Orders with stock, tax and per-request idempotency keys; concurrent orders never oversell (tested with 20 parallel requests) |
| ERP and financial integration | Journal posting with an external reference, double-entry balance checks, outbox with retry, backoff and dead-letter, reconciliation |
| Performance profiling and tuning | Measured index change on the outbox claim query, below |
| Angular | `web/`: standalone components, signals, one screen that drives the whole flow |
| DevSecOps CI | `order-erp-ledger-sync` job in `.github/workflows/projects-ci.yml`: build with warnings as errors, tests against a real SQL Server 2022 service container, Angular build, Docker build |
| Azure and on-prem deploy | `infra/main.bicep` (App Service + Azure SQL); the same container runs on any Docker host |

## Design notes

- **No lost orders.** The order, its lines, the stock change and the outbox row are written in one transaction (`usp_PlaceOrder`). The ERP is never called inside it.
- **No duplicate orders.** A unique key on `IdempotencyKey`, checked under `UPDLOCK, HOLDLOCK`, so ten concurrent requests with one key create one order.
- **No double posting.** The worker is at-least-once; `usp_PostJournal` is idempotent on `ExternalRef` (`ORD-<id>`), so a retry after a lost reply returns the existing document.
- **Safe parallel workers.** `usp_ClaimDue` takes rows with `UPDLOCK, READPAST` and an in-flight lease (`LockSeconds`), so a crashed worker's rows come back.
- **Money is integer cents**, tax is integer half-up (8.25%), identical in C# and T-SQL.
- **Reconciliation** compares posted orders with ERP journals and reports each difference with a reason instead of one total.

## Performance: outbox claim query

The worker repeatedly asks "which orders are due?". With 200,000 outbox rows and 40 pending, measured by the `PerfTests` xUnit test on SQL Server 2022 (CU16, Linux container, 36 tests green on that run), average of 50 runs:

| | logical reads | avg ms | plan |
|---|---:|---:|---|
| no index on due rows | 1,622 | 22.58 | Clustered Index Scan, Sort |
| filtered index `IX_Outbox_Due (DueAt, OrderId) WHERE Status IN ('Pending','InFlight')` | 2 | 0.65 | Index Seek, Top |

The filtered index only holds unfinished rows, so it stays tiny while posted rows pile up, and the worker query cost no longer grows with history. The test fails if the seek or the 100x drop disappears. CI re-runs it and writes the table to the job summary.

## Run it

```
# live-demo mode, no database needed (in-memory store)
dotnet run --project src/OrderLedger.Api

# SQL Server mode
docker run -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD='Your-Passw0rd!' -p 1433:1433 mcr.microsoft.com/mssql/server:2022-latest
Store__Kind=sqlserver ConnectionStrings__Sql='Server=localhost,1433;Database=master;User Id=sa;Password=Your-Passw0rd!;TrustServerCertificate=True' dotnet run --project src/OrderLedger.Api

# tests (the SQL Server tests and the perf test run only when ORDERLEDGER_SQL is set)
ORDERLEDGER_SQL='Server=localhost,1433;Database=master;User Id=sa;Password=Your-Passw0rd!;TrustServerCertificate=True' dotnet test tests/OrderLedger.Tests

# front end build (output goes into the API's wwwroot in the Dockerfile)
cd web && npm install && npm run build
```

## What the live demo uses

The live demo runs the in-memory store, not SQL Server. The demo hosts are ARM machines and SQL Server 2022 images are x86 only (Azure SQL Edge, the ARM option, is retired). Both stores implement the same two interfaces and run the **same 11 contract test cases**: the memory store everywhere, the SQL Server store in CI and locally against a real SQL Server 2022 container. The schema, procedures and index above are exercised by those runs, not by the live page. The ERP is simulated in the same process and its faults are injected from the buttons.

## Deploy to Azure

```
az group create -n orderledger-rg -l westus3
az deployment group create -g orderledger-rg -f infra/main.bicep -p sqlAdminPassword='<strong password>'
dotnet publish src/OrderLedger.Api -c Release -o out && cp -r web/dist/web/browser out/wwwroot
cd out && zip -r ../app.zip . && cd ..
az webapp deploy -g orderledger-rg -n <app name from the deployment output> --src-path app.zip --type zip
```

App Service gets `Store__Kind=sqlserver` and the Azure SQL connection string; `DbBootstrap` creates the schema on first start. For production, replace the SQL login with a managed identity and keep the secret in Key Vault.

## Technical details

- Endpoints: `GET /health`, `GET /api/status`, `GET /api/products`, `GET|POST /api/orders` (`Idempotency-Key` required), `GET /api/ledger`, `GET /api/reconciliation`, `POST /api/reconciliation/repair`, `POST /api/sync/run`, and the demo controls `POST /api/erp/{outage,fail-next,lose-reply,drift}` and `POST /api/demo/reset`.
- Orders are capped at 400 per run on the public demo (reset clears it).
- Tests: `tests/OrderLedger.Tests` (xUnit): tax math, reconciler finding kinds, backoff, API behaviour through `WebApplicationFactory`, the shared store contract (idempotency, concurrency, outage retry, lost reply, dead-letter and repair, reconciliation), and the perf test.
