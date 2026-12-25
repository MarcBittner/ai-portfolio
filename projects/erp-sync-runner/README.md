# Price and stock sync desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://erp-sync-runner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-239120)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![React 18](https://img.shields.io/badge/React-18-61DAFB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1)

A clothing wholesaler keeps prices and stock in its business system, and shop buyers order
from a separate platform. When the copy between them fails, a buyer sees an old price or
"out of stock". This desk runs the copy and shows support the records that did not land.

**Live demo: [erp-sync-runner.demo.tanglement.ai](https://erp-sync-runner.demo.tanglement.ai)**

The accounts, items and numbers are invented. Visitors share one set of data.

![The buyer check above the records that need a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/erp-sync-runner/docs/main.webp)

## Try it

1. Press **Reset sample data**. Under **Buyer check**, Hillcrest Country Club wants 24 grey quarter zips. It sees $55.10 each and 0 in stock, with a note that a newer price is held.
2. Leave **Acting as** on Support and press **Approve price**. It is refused. Change **Acting as** to Account manager and press it again. The price becomes $29.45 each.
3. In the SAP-504 row, change **Item code** from `QZIP-GREY-L` to `QZIP-GRY-L` and press **Fix and replay**. Buyer check now shows 48 in stock.
4. Press **Run** NetSuite price lists. The first read fails and the connection drops during the write. Both are retried, and the run writes 0 records.

## What it does

| Part | What it does |
|---|---|
| Buyer check | What one account sees for an item and quantity, with the version of each value |
| Records that need a person | Held price drops to approve or decline, and rejected records to fix and replay |
| Sync runs | Runs either feed and shows each step, attempt and count |
| Audit trail | A log of sync runs, fixes, approvals and declines |

## Why it is built this way

- **A retry does not write a value twice.** A key made from the record's source id and version is saved with the new value in one transaction. The limit: a changed record that keeps the version number of one already written is ignored.
- **A bad record stops on its own, with its reason.** The rest of the run carries on. A source that stays unavailable through each retry is different: it fails the run.
- **A sync run does not write a large price drop.** A newer price that is above zero and more than 20% under the known one leaves the old price in place. There is no sign-in, so anyone can choose that role.
- **Retry counts and waits are configuration.** `pipelines.json` sets them for each feed, with the approval limit and the planted faults. A new feed still needs code to read its records.

![A sync run with its failed and retried attempts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/erp-sync-runner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page] --> A[ASP.NET Core API]
  A --> E[Sync engine: extract, validate, load]
  F[Stand-in business system feeds] --> E
  A --> S[Support actions]
  E --> R[Record rules]
  E --> D[(PostgreSQL)]
  S --> D
```

## Stack

| Layer | Choice |
|---|---|
| API | C# on .NET 8, ASP.NET Core minimal API |
| Database | PostgreSQL through Npgsql |
| Web | React 18 and TypeScript, built with Vite |
| Tests | xUnit for rules and API, Vitest for the page helpers |

## Run it

You need the .NET 8 SDK, Node and a PostgreSQL server. The first line below starts one with Docker.

```sh
docker run -d -p 127.0.0.1:55432:5432 -e POSTGRES_PASSWORD=desk postgres:16
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/erp-sync-runner
export DATABASE_URL=postgres://postgres:desk@localhost:55432/postgres
cd web
npm ci
npm run build
npm test
cd ..
dotnet test tests/SyncRunnerTests
dotnet run --project src/SyncRunner
```

Then open http://localhost:8080. The app and tests rebuild their tables, so use a database you can lose.

## Technical details

**Rules.** A record whose id and version were not written before is rejected when its item is unknown, its price is zero or less, or its stock is not a whole number of zero or more. A price or stock with a version no newer than the stored one is left unchanged. The buyer check takes 5% off from 24 units and 10% off from 72.

**The faults.** The business systems are stand-ins inside the app. Each run of a feed meets one failed read and one dropped connection during the write, both planted on purpose.

**Data.** The data is rebuilt when the app starts and on **Reset sample data**, and both feeds are then run once.

**Privacy.** There is no sign-in, so do not type real details. Other visitors see your changes.

**Not included.** A real connector, scheduled runs, several brands and sign-in.
