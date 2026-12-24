# Medallion merge and sync dashboard

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://medallion-merge-sync-dashboard-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

An agency's sales, advertising and time records sit in three systems, and the same export is often
loaded twice. This app cleans the exports, combines them into one table with a row for each client and month, and
shows that loading a file again does not change the totals.

**Live demo: [medallion-merge-sync-dashboard-demo.tanglement.dev](https://medallion-merge-sync-dashboard-demo.tanglement.dev)**

The clients, deals, spend and hours are invented.

![The dashboard after two exports, with the row counts for each table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/medallion-merge-sync-dashboard/docs/main.webp)

## Try it

1. Press **Reset**, then **1. Load export 1**. The tables fill and the dashboard appears.
2. Press **2. Load export 2**. It overlaps the first: some deals are new, some changed, and one bad row is set aside.
3. Press **3. Replay export 2**. The page reports 0 rows changed.
4. Press **Reset**, set **Data path** to `live-shaped (NDJSON export round trip)` and load both exports again. The totals are the same.
5. Under **The MERGE statements the warehouse runs**, open `silver_deals` to read the SQL.

## What it does

| Part | What it does |
|---|---|
| Load export | Runs an export through three layers of tables and counts rows added, changed, skipped and set aside |
| Dashboard | Won and open deals, ad spend and hours, by client and month |
| Largest deals | The biggest deals for the chosen client |
| Tables, owners and decisions | Which system owns each table, and why |
| The MERGE statements | The SQL that goes with the main tables, generated from the same table list |

## Why it is built this way

- **Loading the same export again changes no rows.** Cleaned rows are matched by their own key, and a row replaces another only if it is newer. Order still matters: loading export 2 before export 1 gave slightly different ad spend and hours, because some rows changed without a newer time.
- **A bad row does not stop the load.** It fails the cleaning step, is counted, and the rest go through. The page shows the count but not the row, so finding it means looking in the first layer.
- **A table has one owner.** The table list is checked before each load, and a table that mixes sources needs a written decision. The check covers the list, not who writes to a real warehouse.
- **The dashboard reads a copy.** A sync step carries the combined table over, so the totals are not read from the warehouse tables. That is a rule in the code, not a permission: here both live in the memory of one server.

![A replayed export with no rows changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/medallion-merge-sync-dashboard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Sales, ads and time exports] --> B[Bronze: raw rows]
  B --> S[Silver: cleaned rows]
  S -->|bad row| Q[Set aside and counted]
  S --> G[Gold: client and month]
  G -->|sync| R[Read model]
  R -->|tRPC| D[Next.js dashboard]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15, React 19 |
| API | tRPC 11, input checked with Zod |
| Data | In memory, with `MERGE` SQL generated for a warehouse |
| Example setup | Terraform and Terragrunt files under `infra`, not applied |
| Tests | Jest |

## Run it

Needs Node 22. No database and no key. The page opens on port 3000.

```bash
npm ci
npm test
npm run dev
```

## Technical details

- **Privacy:** no sign-in. Visitors share the same tables, and a reset clears them.
- **Data:** both exports are generated in `lib/fixtures.ts`. No outside system is called.
- **SQL:** the statements are shown, not run. The gold table is loaded here by comparing contents and removing old rows, which its SQL does not do.
- **Months:** a deal counts in the month of its last change, so a late edit moves it to another month.
- **Tests:** 9 tests cover replays, stale rows, the bad row, both data paths, table owners and totals.
- **Not included:** a real warehouse, a scheduler, and history of past values.
