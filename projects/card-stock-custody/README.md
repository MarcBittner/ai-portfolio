# Prepaid card stock for ships and offices

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://card-stock-custody-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![Vue](https://img.shields.io/badge/Vue-4FC08D?logo=vuedotjs&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

A company that pays ship crews with prepaid cards keeps stacks of blank cards in offices
and on board, and each one has to be accounted for. This app scans them in, moves them,
records their destruction and shows where stock is low or a card has gone missing.

**Live demo: [card-stock-custody-demo.tanglement.dev](https://card-stock-custody-demo.tanglement.dev)**

The offices, ships and people are invented.

![The dashboard with stock by ship and office](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/card-stock-custody/docs/main.webp)

## Try it

1. Press **Reset sample data**. The dashboard shows 85 cards in stock, 8 in transit and 1 unaccounted for, and MT Silver Tern is marked "Below minimum".
2. Under **Waiting to be checked in**, press **Check in**, then **Add sample cards**. Press **Remove** beside PC-000066, then **Check in delivery**. The message records PC-000066 as missing.
3. Press **Transfer**. Set **I am at** to the head office and **Send to** to MV Cape Meridian. Type PC-000003 in the barcode box and press **Add**. The card is flagged as held at the Rotterdam port office.
4. Press **Back office**, type PC-000058 under **Barcode** and press **Search**. You see that card received, sent and reported missing.
5. Press **Scan cards**, then **Show barcodes to scan**. Three barcodes appear, for a phone's camera to read with **Use camera**.

The demo is shared, so another visitor can reset or change it while you look.

## What it does

| Part | What it does |
|---|---|
| Dashboard | Counts, stock by location with low stock marked, missing cards, open transfers and latest movements |
| Scan cards | Receive, check in, transfer or destroy cards, by typing or camera |
| Back office | Card history with CSV export, minimum stock levels and new locations |

## Why it is built this way

- **A scan list is saved whole or not at all.** It is written in one transaction, and a refused card stops the save. The limit: checking in part of a delivery records the rest as missing, by design.
- **Two transfers do not both take one card.** The database locks the rows of the cards being sent. The limit: the flags shown while scanning are an earlier check and can be out of date.
- **A movement is not edited afterwards.** A database trigger refuses an update or delete of a movement. The limit: anyone can press **Reset sample data**, which removes the movements you made.
- **Destruction names a second person.** The save needs a witness and a reason, and the witness name must differ from yours. The limit: names are typed, not checked, so "Ana." can witness for "Ana".
- **Scans take stock barcodes.** A saved code is PC- and six digits, after spaces are trimmed and letters capitalised. The limit: names and reasons are free text, so a card number typed there is stored.

![A transfer list with a card held elsewhere flagged](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/card-stock-custody/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  V[Vue page] --> A[ASP.NET Core API]
  C[Phone camera] --> V
  A --> R[Card rules]
  A --> D[(PostgreSQL)]
  D --> T[Trigger on movements]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Vue, TypeScript, Vite |
| Barcodes | Code 128, read by ZXing and drawn by JsBarcode |
| API | C#, ASP.NET Core |
| Database | PostgreSQL through Dapper and Npgsql |
| Tests | xUnit, Vitest, Playwright |

## Run it

Needs the .NET 8 SDK, Node 22 and an empty database on PostgreSQL 14 or later. Put its address in
`DATABASE_URL`; the app creates the tables and sample data. Then open port 8080.

```bash
cd projects/card-stock-custody/web
npm ci
npm run build
cd ..
export DATABASE_URL=postgres://user:password@localhost:5432/cards
WEB_DIST="$PWD/web/dist" dotnet run --project src/CardCustody.Api
```

## Technical details

- **Limits:** the server refuses a scan list over 200 cards. The history screen shows the latest 200 movements.
- **Camera:** the reader is JavaScript, so it does not use the browser's own barcode detector. It was not tried on a physical phone.
- **Privacy:** there is no field for a card number. Visitors share the data.
- **Docker:** the image starts its own PostgreSQL, or uses `DATABASE_URL` when set.
- **Tests:** the xUnit flow tests run against a real PostgreSQL and reset it. Playwright drives the main flows, including a camera read from a generated video.
- **Not included:** sign-in and roles, offline scanning and schema migrations.
