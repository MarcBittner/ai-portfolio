# Brand Onboarding Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://brand-onboarding-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

An online brand that has just joined a marketing platform wants to know which of its ads
bring customers worth paying for. This app imports the store's orders and the ad spend,
works out what each new customer cost, and lists what to do this week.

**Live demo: [brand-onboarding-desk-demo.tanglement.dev](https://brand-onboarding-desk-demo.tanglement.dev)**

The brand, its customers, its orders and the ad platforms are invented.

![What to do this week and campaign results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brand-onboarding-desk/docs/main.webp)

## Try it

The demo is shared, so another visitor can change it while you look.

1. Press **Start over**, then **Import Shopify orders**. The first card says it is connected and shows an order count and a sales total.
2. Press **Import ad spend**. **What to do this week** appears with four actions, followed by a table of campaign results.
3. Press the first **Pause campaign**, on "Towels: broad audience". Its result changes to Paused and the action leaves the list.
4. Press **Add tracking tag**. The result for "Brand name keywords" changes from Not tracked to Waiting for orders.
5. Press **Sync Shopify again** and **Sync ads again**. **What happened** reports 0 new orders and the campaign days the platform restated. Nothing was counted twice.

## What it does

The app is one screen.

| Part | What it does |
|---|---|
| Shopify store | Imports orders in pages and shows recent orders and sales |
| Ad accounts | Imports 30 days of daily spend from a social and a search ad platform |
| Act on it | Counts the open actions |
| What to do this week | Offers to pause a campaign, tag its link or draft a message to lapsed customers |
| Campaign results | Spend, new customers, cost and first-order profit for each campaign, with a result |
| What happened | The last six imports and actions |

## Why it is built this way

- **A campaign is judged on the first order of each new customer it brought.** A running, tagged campaign with stock reads Losing money when spend per new customer is more than that order earns after product cost, both rounded to the cent. Limit: later orders are not counted, so a campaign that pays back through repeat buying still reads as losing.
- **A link with no tag reads as Not tracked, not as losing money.** No order can be credited to it. After tagging it reads Waiting for orders until a new customer's first order carries the tag, which in this demo does not happen. Limit: a paused or out-of-stock campaign shows that result first.
- **A repeated import does not count an order or a day of spend twice.** Orders are keyed by id, and each page is saved with its cursor in one transaction, so an import stopped by a failed request resumes. A server restart starts over. Spend is keyed by platform, campaign and day, and a restated day replaces the old figure. Limit: an order edited on the store side is not updated.
- **A pause or a new tag goes to the ad platform before the database.** The app then saves the platform's reply. The server also refuses an action that is no longer on the open list. Limit: the platforms here are stand-ins that accept each change.

![Campaign results after the actions were taken](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brand-onboarding-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|JSON| E[Express API]
  S[Shopify stand-in] --> E
  A[Two ad platform stand-ins] <-->|spend, pause, tag| E
  E -->|SQL| D[(PostgreSQL)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Server | Express on Node 22 |
| Data | PostgreSQL with parameterised SQL through `pg` |
| Tests | Vitest |

## Run it

Needs Node 22 and an empty PostgreSQL database. Starting the app drops and recreates its tables. Set `DATABASE_URL` to your own database, then open port 8080.

```bash
export DATABASE_URL=postgres://user:password@localhost:5432/dbname
npm ci
npm run build
npm test
npm start
```

## Technical details

- **Stand-ins:** the store answers in pages with a cursor and can reply "429 Too Many Requests", which the import retries. One ad platform sends spend as decimal strings and the other in millionths of a dollar.
- **Restating:** the first repeat pull raises the last two days of spend, as ad platforms often do.
- **Windows:** spend is summed over all stored days, and the order card counts 31 days. If spend is synced again on a later day, its total covers more than the 30 days the page names.
- **Shared demo:** write requests run one at a time in the server. Data is rebuilt at each start and by **Start over**.
- **Win-back:** **Create win-back draft** saves a message and a customer count. Nothing is sent.
- **Image:** the `Dockerfile` starts its own PostgreSQL 15, or uses `DATABASE_URL` when set.
- **Data:** a fixed set of products and campaigns, with order dates counted back from today.
- **Tests:** money parsing and verdict rules, plus the API against a real database: a resumed import, repeated syncs and the actions. The API tests are skipped without `DATABASE_URL`.
- **Not included:** real platform accounts, sign-in, more than one brand, and sending messages.
