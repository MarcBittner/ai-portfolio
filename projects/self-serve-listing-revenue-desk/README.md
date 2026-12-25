# Self-Serve Listing Revenue Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://listing-revenue-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A local media company sells promoted events and business listings to small businesses each
month. Some buyers stay and others cancel. This app groups them by the job they bought for,
tests whether a checkout change earned money, and lets you place an order as a buyer would.

**Live demo: [listing-revenue-desk.demo.tanglement.ai](https://listing-revenue-desk.demo.tanglement.ai)**

All businesses, figures and quotes are invented.

![Revenue by job, with the renewal table and monthly revenue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-serve-listing-revenue-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then open **Revenue by job**. In **Which jobs renew**, the row **Announce we are new or changed** has the weakest **Month 2** and **Month 4** figures.
2. Press **Fill the room for a date** in the table. The card below shows push, pull, habit and anxiety, a **Next bet** with its stop rule, and recent orders and cancellations.
3. Press **Holdout proof**. With **All visitors** selected it reads **Ship it**. Set **Segment** to **Bring people in on slow days**: it reads **Not proven yet** and credits no revenue.
4. Press **Self-serve checkout**, keep the filled-in values and press **Place test order**. An order number appears and **Monthly recurring revenue** rises by $29.
5. Set **What do you need done?** to **Announce we are new or changed**. **Plan** offers $49 once. Press **Reset sample data** to clear test orders.

## What it does

- **Revenue by job.** Paying subscriptions, revenue and renewal for four jobs, with a card for the job you pick.
- **Holdout proof.** Compares the old checkout with one that asks the job first.
- **Self-serve checkout.** Places a test order. No card is asked for.

## Why it is built this way

- **Jobs can show what products hide.** The featured listing serves two jobs: one keeps 88% of buyers into month 2, the other 41%. The limit: the sample data was generated with different cancel rates for each job.
- **Revenue is credited only when the 95% interval sits above zero.** The app compares 90-day revenue per visitor in two groups. The limit: it is a normal approximation on invented visitors.
- **A one-time price is only for a job that happens once.** The server refuses it for the other jobs. The limit: the buyer picks the job, and nothing checks that the pick is honest.
- **A reset gives back the same starting data.** A seeded generator builds it. The limit: orders placed since the start are lost.

![Holdout proof showing a segment that is not proven](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-serve-listing-revenue-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Seeded sample data] --> S[In-memory store]
  S --> M[Revenue and holdout math]
  M --> A[Next.js API routes]
  A --> P[Single web page]
  P -->|test order, reset| A
```

## Stack

| Part | Used |
|---|---|
| App | Next.js 15, React 19 |
| Language | TypeScript |
| Data | In memory |
| Tests | Vitest |

## Run it

Tested with Node 22.

```sh
cd projects/self-serve-listing-revenue-desk
npm ci
npm test
npm run dev
```

Then open http://localhost:3000.

## Technical details

- **Data:** the orders and visitors are generated. State is shared by all visitors. It resets on restart, and when an order arrives after the list passes 5000.
- **API:** `GET /api/state`, `POST /api/order`, `POST /api/reset` and `GET /health`.
- **Limits:** a business name is required, and very long names are refused. The five towns are a fixed list.
- **Tests:** recurring revenue, renewal of young groups, the holdout rule and order checks.
- **Not included:** payments, sign-in, a database and analytics links.
