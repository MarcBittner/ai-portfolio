# Order to ERP ledger sync

**Live demo:** https://order-ledger-sync.demo.tanglement.ai · **Code:** https://github.com/MarcBittner/ai-portfolio/tree/main/projects/order-erp-ledger-sync

A small online shop that saves orders in **SQL Server** and posts each one to a financial ledger (a stand-in ERP) through a background worker. Break the ERP on purpose and watch what a real integration has to survive: outages, lost replies, duplicate requests, and a ledger that drifts out of step with the shop.

**Live demo:** https://order-ledger-sync.demo.tanglement.ai (open it, follow the five-step "Try this" box on the first screen)

Stack: ASP.NET Core 8 Web API and a shared .NET Standard 2.0 / .NET Framework 4.8 library (C#), SQL Server T-SQL schema and stored procedures, Shopify webhook intake, JD Edwards F0911 journal export, Angular 18 front end, xUnit and BenchmarkDotNet, GitHub Actions CI with security scanning, Azure (Bicep and az CLI) and on-prem (IIS and systemd) deploys.

## What you can do in two minutes

1. Place an order. It shows Pending, then Posted, and a balanced journal (receivable debit, revenue and sales-tax credits) lands in the ERP ledger.
2. Press **Resend same request**. The `Idempotency-Key` header makes the shop return the same order: no second order, no second journal, stock taken once.
3. Press **ERP outage on** and place two orders. They are saved at once and wait in the outbox. Attempts and backoff climb (2 s, 4 s, 8 s, capped at 30 s). After 5 failed attempts an order goes to the dead-letter state. **ERP back** and they post.
4. Press **Lose next reply** and place an order. The ERP writes the journal but the answer never arrives. The retry sends the same external reference and the ledger returns the existing journal. No double posting.
5. Press **Delete newest ERP journal** or **Change newest ERP amount**. **Reconciliation** names the order and the difference (`MissingInErp`, `AmountMismatch`, also `Stuck`, `Lagging`, `Orphan`, `Unbalanced`). **Repair** re-queues the affected orders.

## Where each part of the stack is

| What the work needs | Where it is here |
|---|---|
| .NET Core and .NET Framework, C#, Web API | `src/OrderLedger.Api` (ASP.NET Core 8 minimal API, hosted `BackgroundService`). `src/OrderLedger.Contracts` is a library multi-targeted `netstandard2.0;net48` holding the money, posting-rule, webhook-signature and JD Edwards code. It is compiled for .NET Framework 4.8 with the reference-assembly NuGet package (builds on Linux) and **run** on the real .NET Framework 4.8 runtime by `tests/OrderLedger.Framework.Smoke` in the `framework48` Windows CI job. There is no ASP.NET (System.Web) Web API host for Framework here: the Framework part is the shared library, which is how an existing Framework application would consume this code. |
| SQL Server schema and stored procedures | `Db/001_schema.sql`, `Db/002_procs.sql`: constraints, filtered index, sequence, `usp_PlaceOrder`, `usp_ClaimDue`, `usp_PostJournal`, applied on start by `DbBootstrap`. In SQL Server mode (`Store__Kind=sqlserver`, the Azure and CI mode) every order, claim and posting goes through these procedures. |
| Git, TFS | Git with CI on every push. `docs/REPOSITORY.md` describes the TFVC to Git move (documented procedure, not run against a TFS server). |
| E-commerce integration | `Shopify.cs`: `POST /api/webhooks/shopify/orders-create` in Shopify's `orders/create` format, verified with the `X-Shopify-Hmac-Sha256` HMAC-SHA256 header, idempotent on the Shopify order id, 201/200/401/422 answers. UI card **Shop webhook** has the *Send sample order webhook*, *Replay* and *Bad signature* buttons. Tests: `WebhookTests.cs`. Also stock, tax and per-request idempotency keys; 20 parallel orders never oversell. |
| ERP and financial integration | Ledger posting with an external reference, double-entry checks, outbox with retry, backoff and dead-letter, reconciliation. **JD Edwards:** `JdeF0911.cs` turns posted journals into an F0911 Z-file (F0911Z1) batch: document type JE, ledger AA, Julian dates, `business unit.object` account mapping, credits negative; `GET /api/jde/f0911` and `/api/jde/f0911.csv`; an unmapped account fails the batch. Modelled on the documented F0911Z1 columns; it has not been loaded into a live JD Edwards system. |
| Angular, HTML, JavaScript | `web/`: Angular 18 standalone components and signals, Node.js build. |
| Performance profiling and tuning | SQL index before/after and BenchmarkDotNet numbers, below. |
| Azure and on-prem | Azure: `scripts/deploy-azure.sh`, `infra/main.bicep` (App Service Free F1 and the free Azure SQL offer). On-prem: Docker image on an Oracle VM (the live demo), `deploy/onprem/deploy-iis.ps1` (Windows Server, IIS, ASP.NET Core Hosting Bundle), `deploy/onprem/deploy-systemd.sh` (Linux). |
| CI and DevSecOps | `.github/workflows/order-erp-ledger-sync-ci.yml`: `build-test` (build with warnings as errors, tests against a SQL Server 2022 service container, Angular build, Docker build), `framework48` (Windows), `security` (NuGet vulnerability audit that fails on high or critical, Trivy secret, dependency and misconfiguration scan, Trivy container image scan that fails on fixed high or critical) and `codeql` (CodeQL for C#). |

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

## Performance: .NET hot paths (BenchmarkDotNet)

Measured with BenchmarkDotNet 0.14.0 `--job short` (3 iterations, so wide error bars) on an AMD Ryzen 9 5950X, Ubuntu 24.04, .NET SDK 8.0.428. Raw log: `benchmarks/results.md`. Run it with `dotnet run -c Release --project benchmarks/OrderLedger.Bench -- --filter '*'`.

| Benchmark | Mean | Allocated |
|---|---:|---:|
| `OrderMath.Tax` | 0.4 ns | 0 |
| Verify a Shopify webhook signature (HMAC-SHA256) | 1.9 us | 480 B |
| Build an F0911 batch from 1,000 journals (3,000 rows) | 502 us | 654 KB |
| Place 20 orders and post them (in-memory store) | 19.9 us per call | 48 KB |

Only BenchmarkDotNet was used here; no `dotnet-counters` or `dotnet-trace` session is claimed. The F0911 batch is the allocation hot spot; it is a nightly-scale export, not a request path.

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

The live demo on the Docker host runs the in-memory store, not SQL Server; the Azure deployment (above) runs SQL Server mode. The demo hosts are ARM machines and SQL Server 2022 images are x86 only (Azure SQL Edge, the ARM option, is retired). Both stores implement the same two interfaces and run the **same 11 contract test cases**: the memory store everywhere, the SQL Server store in CI and locally against a real SQL Server 2022 container. The schema, procedures and index above are exercised by those runs, not by the live page. The ERP is simulated in the same process and its faults are injected from the buttons.

## Deploy to Azure ($0: free Azure SQL offer and App Service F1)

```
az login
scripts/deploy-azure.sh orderledger-rg westus2
```

That script runs these steps (nothing here is a paid SKU):

```
az group create -n orderledger-rg -l westus2
az sql server create -g orderledger-rg -n <sql> -l westus2 -u orderledgeradmin -p <generated> --minimal-tls-version 1.2
az sql db create -g orderledger-rg -s <sql> -n orders --edition GeneralPurpose --family Gen5 --capacity 2 --compute-model Serverless \
  --use-free-limit --free-limit-exhaustion-behavior AutoPause --auto-pause-delay 60 --backup-storage-redundancy Local
az sql server firewall-rule create -g orderledger-rg -s <sql> -n AllowAzureServices --start-ip-address 0.0.0.0 --end-ip-address 0.0.0.0
az appservice plan create -g orderledger-rg -n orderledger-plan --is-linux --sku F1
az webapp create -g orderledger-rg -p orderledger-plan -n <app> --runtime "DOTNETCORE:8.0"
az webapp config appsettings set -g orderledger-rg -n <app> --settings Store__Kind=sqlserver "ConnectionStrings__Sql=<connection string>"
dotnet publish src/OrderLedger.Api -c Release -o out && cp -r web/dist/web/browser out/wwwroot && (cd out && zip -r ../app.zip .)
az webapp deploy -g orderledger-rg -n <app> --src-path app.zip --type zip
```

`infra/main.bicep` is the same thing as a template. The free database offer auto-pauses when its monthly free vCore seconds are used up, so it never bills. The connection string lives only in App Service settings and the generated secrets file, never in git. For production, replace the SQL login with a managed identity and keep the secret in Key Vault.

**Status:** the Azure deployment is not live yet. It needs an Azure subscription; the account used for this project had none at the time of writing, so the live demo above runs on a Docker host (the on-prem path below).

## Deploy on-prem

- **Docker (what the live demo uses):** `docker build -t order-ledger .` then `docker run -p 8080:8080 order-ledger`, or `scripts/deploy-oracle.sh order-erp-ledger-sync` in this repo for the Oracle VM.
- **Windows Server and IIS:** install the ASP.NET Core 8 Hosting Bundle, then in an elevated PowerShell `deploy/onprem/deploy-iis.ps1 -SqlConnection '<connection string>'`. It publishes, writes `web.config` (in-process hosting), creates the app pool and site and checks `/health`. CI runs the publish and `web.config` steps on a Windows runner with `-SkipIis`; creating the IIS site itself has not been run in CI.
- **Linux server:** `sudo deploy/onprem/deploy-systemd.sh --sql '<connection string>'` installs the app under `/opt/orderledger` as a systemd service with the settings in `/etc/orderledger/orderledger.env`.

## Technical details

- Endpoints: `GET /health`, `GET /api/status`, `GET /api/products`, `GET|POST /api/orders` (`Idempotency-Key` required), `POST /api/webhooks/shopify/orders-create` (HMAC signed), `POST /api/webhooks/shopify/sample?mode=new|replay|bad-signature`, `GET /api/jde/f0911` and `/api/jde/f0911.csv`, `GET /api/ledger`, `GET /api/reconciliation`, `POST /api/reconciliation/repair`, `POST /api/sync/run`, and the demo controls `POST /api/erp/{outage,fail-next,lose-reply,drift}` and `POST /api/demo/reset`.
- The Shopify webhook secret comes from `Shopify:WebhookSecret`; the public demo uses a published demo value because the sample button signs with it.
- Orders are capped at 400 per run on the public demo (reset clears it).
- Tests: `tests/OrderLedger.Tests` (xUnit): tax math, reconciler finding kinds, backoff, API behaviour through `WebApplicationFactory`, the shared store contract (idempotency, concurrency, outage retry, lost reply, dead-letter and repair, reconciliation), and the perf test.
