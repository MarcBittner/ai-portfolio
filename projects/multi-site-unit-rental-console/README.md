# Multi-Site Unit Rental Console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-site-unit-rental-console.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A chain of storage facilities must not rent one unit to two people, and its managers need to
know who is behind on rent without waiting. This app lets you rent units across 24 sites, find
out why a report is slow, check the repair, and see whether the team's plan still holds.

**Live demo: [multi-site-unit-rental-console.demo.tanglement.ai](https://multi-site-unit-rental-console.demo.tanglement.ai)**

All sites, renters, leases and payments are invented.

![Available storage units across the sites, with rent buttons and the query plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-site-unit-rental-console/docs/main.webp)

## Try it

1. Open **1 · Find and rent units** and press **Two renters at once** on a unit. One request gets 201, the other 409, and the page says that 1 lease exists.
2. Open **2 · Production incident**. If the index is shown as present, press **Roll back index** first. Then press **Run report: one query per lease**. The page shows more than 800 queries, the time they took, and 62 late leases.
3. Press **Apply index** and run the same report again. The time drops sharply. Press **Run report: single joined query** to get the same 62 leases from one query.
4. Open **3 · Review and sprint** and press **Review this patch**. The first version of the repair gets "changes requested" with six findings. Pick the button that starts with **The patch after review** and review again: it is approved.
5. Below it, press **Cut from sprint** on the 5-point item. The plan turns from at risk to on track. Press **Add as 8 points** and it is at risk again. Other visitors share this board, so it may start changed.

## What it does

| Part | What it does |
|---|---|
| Start here | Says what the three jobs are and links to each |
| Find and rent units | Filters free units by site, size, rent and climate, rents one, and shows how full the first six sites are |
| Production incident | Runs a late-rent report two ways, with or without an index, and lists the runs side by side |
| Review and sprint | Checks a code patch line by line, and forecasts whether the sprint's points will be done |

## Why it is built this way

- **One unit gets one active lease.** Renting changes the unit only if it is still free, inside a transaction. A unique index on active leases backs that up in the database. The limit: it covers this one database, and the app has no step to end a lease.
- **The report repair changes speed, not the answer.** Both versions of the report are kept, and a test compares their counts and first eight rows. The limit: the times are measured inside one process, and the network figure on the page is an estimate of 1 ms per query.
- **The query plan on the page is the database's own.** The server has the database explain the query and prints the reply. A search over all sites sorts the free units first. The limit: for one query per lease, only the payment lookup is explained.
- **The patch review is a fixed list of rules.** Six rules look at the added lines and at whether a test file changed. The limit: they match text. SQL split into pieces, or a query hidden in another function, passes.

![The slow report and the repaired one listed side by side with the same number of leases](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-site-unit-rental-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|JSON| H[Node HTTP server]
  H --> U[Unit search and renting]
  H --> I[Late-rent report and index switch]
  H --> S[Sprint forecast]
  H --> R[Patch rules]
  U --> D[(SQLite in memory)]
  I --> D
  S --> D
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, bundled with esbuild |
| Server | Node's own HTTP server, which runs the TypeScript files directly |
| Data | SQLite through `node:sqlite`, held in memory |
| Tests | Node's test runner |

## Run it

Needs Node 22.20 or newer. No database to install.

```bash
npm install
npm test
npm run typecheck
npm run build:web   # builds the page
npm start           # http://localhost:8080
```

## Technical details

- **Data:** a fixed seed makes 24 sites with 1,000 units each, plus leases and payments. The app's date is fixed at 1 December 2026, so the late leases do not drift.
- **Paging:** each page starts after the last unit id of the page before, so a unit rented in the meantime does not shift the next page.
- **Late rent:** an active lease is late when its last payment is more than 30 days old.
- **Forecast:** points done per day so far, carried on to day 10. The board stays on day 5.
- **Privacy:** there is no login. Visitors share one set of data, including the index and the sprint board, and it resets when the server restarts.
- **Limits:** request bodies over 32 KB are refused, and search numbers outside their range get an error code. An unknown site can give an empty list, and an unknown climate is ignored.
- **Tests:** seven tests run against a smaller data set. None covers the occupancy table.
- **Not included:** payments, move-out, user roles, and running the patches shown on the review screen.
