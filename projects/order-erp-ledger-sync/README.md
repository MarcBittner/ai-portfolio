# Order to ERP ledger sync

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/order-erp-ledger-sync-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/order-erp-ledger-sync-ci.yml)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![C#](https://img.shields.io/badge/C%23-12-239120?logo=csharp&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![SQL Server](https://img.shields.io/badge/SQL%20Server-2022-CC2927?logo=microsoftsqlserver&logoColor=white)](https://www.microsoft.com/sql-server)
[![Angular](https://img.shields.io/badge/Angular-18-DD0031?logo=angular&logoColor=white)](https://angular.dev/)
[![Azure](https://img.shields.io/badge/Azure-deploy%20scripts-0078D4?logo=microsoftazure&logoColor=white)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/order-erp-ledger-sync/infra)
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
7. Press **Delete newest ERP journal** or **Change newest ERP amount**. **Reconciliation** names the order and the difference. **Repair** re-queues it.

## Design

- **No lost orders.** The order, its lines, the stock change and the outbox row commit in one transaction (`usp_PlaceOrder`). The ERP is never called inside it.
- **No duplicate orders.** A unique `IdempotencyKey` checked under `UPDLOCK, HOLDLOCK`. Ten concurrent requests with one key make one order.
- **No double posting.** The worker is at-least-once. `usp_PostJournal` is idempotent on `ExternalRef`, so a retry after a lost reply returns the existing document.
- **Safe parallel workers.** `usp_ClaimDue` uses `UPDLOCK, READPAST` and a lease, so a crashed worker's rows come back.
- **Money is integer cents.** Tax is integer half-up at 8.25%, identical in C# and T-SQL.
- **Reconciliation** reports each difference with a reason, not one total.

## Performance: outbox claim query

The worker keeps asking which orders are due. With 200,000 outbox rows and 40 pending, average of 50 runs on SQL Server 2022:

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

Only BenchmarkDotNet was used. The F0911 batch allocates the most. It is an export, so it is not on the request path.

```
dotnet run -c Release --project benchmarks/OrderLedger.Bench -- --filter '*'
```

## Run it

```
# no database needed: in-memory store
dotnet run --project src/OrderLedger.Api

# SQL Server mode
docker run -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD='Your-Passw0rd!' -p 1433:1433 mcr.microsoft.com/mssql/server:2022-latest
Store__Kind=sqlserver ConnectionStrings__Sql='Server=localhost,1433;Database=master;User Id=sa;Password=Your-Passw0rd!;TrustServerCertificate=True' dotnet run --project src/OrderLedger.Api

# tests (SQL Server and perf tests run when ORDERLEDGER_SQL is set)
ORDERLEDGER_SQL='Server=localhost,1433;Database=master;User Id=sa;Password=Your-Passw0rd!;TrustServerCertificate=True' dotnet test tests/OrderLedger.Tests

# front end
cd web && npm install && npm run build
```

## What the live demo uses

- **Database:** Microsoft SQL Server 2025, a free database at MonsterASP.NET (EU, 1 GB, no card). The app creates the tables and stored procedures from `Db/` when it starts.
- **App:** the Docker image on an Oracle Cloud host, with `Store__Kind=sqlserver`. The connection is encrypted, and the connection string is set only on the host.
- **Check it:** [`/api/status`](https://order-ledger-sync.demo.tanglement.ai/api/status) reports `"store":"sqlserver"`.

The free database has no uptime guarantee and no automatic backups. It holds demo data only.

## Hosting

An in-memory store runs the app with no database. Both stores implement the same interfaces and pass the same contract tests: the memory store everywhere, the SQL Server store in CI.

### Deploy to Azure

The Azure setup uses the free SQL offer and the Free App Service plan, so it costs nothing. It is not live yet because it needs a subscription.

```
az login
scripts/deploy-azure.sh orderledger-rg westus2
```

The script runs these steps:

```
az group create -n orderledger-rg -l westus2
az sql server create -g orderledger-rg -n <sql> -l westus2 -u orderledgeradmin -p <generated> --minimal-tls-version 1.2
az sql db create -g orderledger-rg -s <sql> -n orders --edition GeneralPurpose --family Gen5 --capacity 2 --compute-model Serverless \
  --use-free-limit --free-limit-exhaustion-behavior AutoPause --auto-pause-delay 60 --backup-storage-redundancy Local
az sql server firewall-rule create -g orderledger-rg -s <sql> -n AllowAzureServices --start-ip-address 0.0.0.0 --end-ip-address 0.0.0.0
az appservice plan create -g orderledger-rg -n orderledger-plan --is-linux --sku F1
az webapp create -g orderledger-rg -p orderledger-plan -n <app> --runtime "DOTNETCORE:8.0"
az webapp config appsettings set -g orderledger-rg -n <app> --settings Store__Kind=sqlserver "ConnectionStrings__Sql=<connection string>"
az webapp deploy -g orderledger-rg -n <app> --src-path app.zip --type zip
```

`infra/main.bicep` is the same setup as a template. The free database auto-pauses when its monthly free allowance runs out, so it never bills. The connection string lives only in App Service settings and a local secrets file.

### Deploy on-prem

- **Docker:** `docker build -t order-ledger .` then `docker run -p 8080:8080 order-ledger`. This is how the live demo runs.
- **Windows Server and IIS:** install the ASP.NET Core 8 Hosting Bundle, then run the IIS script with `-SqlConnection` in an elevated PowerShell.
- **Linux:** run the systemd script with `--sql`. It installs a service.
- Script paths are in the technical details.

## Technical details

- **Where each part is:**
  - .NET Core and .NET Framework: `src/OrderLedger.Api` (ASP.NET Core 8). `src/OrderLedger.Contracts` targets `netstandard2.0` and `net48` and holds money, posting rules, webhook signing and the JD Edwards mapping.
  - SQL Server: `Db/001_schema.sql` and `Db/002_procs.sql`. In SQL Server mode every order, claim and posting goes through the stored procedures.
  - Git and migration: `docs/REPOSITORY.md` covers the move from TFVC to Git.
  - E-commerce: `Shopify.cs` and `WebhookTests.cs`.
  - ERP and finance: `JdeF0911.cs`, `JdeTests.cs`, the outbox and the reconciler.
  - Front end: `web/`, Angular 18 built with Node.
  - Performance: The two measured sections below.
  - Azure and on-prem: `scripts/deploy-azure.sh`, `infra/main.bicep`, `deploy/onprem/`.
  - CI and security: `.github/workflows/order-erp-ledger-sync-ci.yml`.
- **Stack:** ASP.NET Core 8 minimal API, hosted `BackgroundService`, `TimeProvider` for testable time, Microsoft.Data.SqlClient, Angular 18 with standalone components and signals.
- **.NET Framework:** `OrderLedger.Contracts` compiles for `net48` using the reference-assembly NuGet package, so it builds on Linux. `tests/OrderLedger.Framework.Smoke` runs it on the real .NET Framework 4.8 runtime in the `framework48` Windows CI job. There is no System.Web Web API host. The library is what an existing Framework application would reference.
- **Shopify intake:** `POST /api/webhooks/shopify/orders-create` checks `X-Shopify-Hmac-Sha256` (base64 HMAC-SHA256 of the raw body, constant-time compare) and uses the Shopify order id as the idempotency key. Answers: 201 created, 200 already had it, 401 bad signature, 422 permanent failure so Shopify stops retrying. Catalog prices win over payload prices. The secret comes from `Shopify:WebhookSecret`. The public demo uses a published value because the sample button signs with it.
- **Security:** content security policy and related headers, a per-client limit of 120 POSTs a minute, a 256 KB webhook body limit, and errors returned as problem details without internals. Reusing an `Idempotency-Key` with a different body returns 409. The database rejects negative amounts, and a late failure report cannot reopen a posted order. A real deployment would give the app a SQL user without schema rights; the demo needs them for setup and reset.
- **JD Edwards:** `GET /api/jde/f0911` and `/api/jde/f0911.csv` map journals to F0911Z1 rows: document type `JE`, ledger `AA`, Julian dates (1000 x years since 1900 + day of year), `business unit.object` accounts (1200 to 100.1200, 4000 to 100.4000, 2200 to 100.2200), credits negative. An unmapped account fails the batch. The columns follow the documented F0911Z1 interface. The batch has not been loaded into a live JD Edwards system.
- **Endpoints:** `GET /health`, `GET /api/status`, `GET /api/products`, `GET|POST /api/orders` (`Idempotency-Key` required), `GET /api/ledger`, `GET /api/reconciliation`, `POST /api/reconciliation/repair`, `POST /api/sync/run`, `POST /api/webhooks/shopify/orders-create`, `POST /api/webhooks/shopify/sample?mode=new|replay|bad-signature`, `GET /api/jde/f0911`, and the demo controls `POST /api/erp/{outage,fail-next,lose-reply,drift}` and `POST /api/demo/reset`.
- **Tests:** `tests/OrderLedger.Tests` (xUnit) covers tax math, reconciler finding kinds, backoff, the API through `WebApplicationFactory`, webhook signing and intake, the F0911 mapping, the shared store contract (idempotency, concurrency, outage retry, lost reply, dead-letter and repair, reconciliation) and the perf test.
- **CI:** `build-test` (warnings as errors, tests against a SQL Server 2022 service container, Angular build, Docker build), `framework48` (Windows: runs the net48 smoke app and the IIS script's publish and `web.config` steps with `-SkipIis`), `security` (NuGet vulnerability audit, Trivy filesystem scan for secrets, dependencies and misconfiguration, Trivy image scan, all failing on high or critical) and `codeql` (C#).
- **On-prem scripts:** `deploy/onprem/deploy-iis.ps1` and `deploy/onprem/deploy-systemd.sh`. Raw benchmark output: `benchmarks/results.md`.
- **Not run:** the IIS site creation, `deploy-systemd.sh` on a server, a TFVC conversion and the Azure deployment.
- **Limits:** the public demo caps orders at 400 per run; reset clears it. The ERP is simulated in the same process and its faults come from the buttons.
