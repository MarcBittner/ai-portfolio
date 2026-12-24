# In-Market Offer Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://in-market-offer-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A brand wants to send an offer to shoppers who are close to buying, without paying a discount to people
who would have bought anyway. This app ranks shoppers by what they did recently, builds the
campaign, holds some of them back, and reports what the offer added.

**Live demo: [in-market-offer-desk-demo.tanglement.dev](https://in-market-offer-desk-demo.tanglement.dev)**

The brand, shoppers and orders are invented, and no message is sent.

![The campaign builder with audience, cost and sample messages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/in-market-offer-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Who this reaches** shows 47 shoppers who get the offer and 14 held back, with a sample message per channel.
2. Set **Discount budget $** to 100. Now 10 shoppers get the offer and 48 are past the budget. Set it back to 1500.
3. Press **Launch campaign**, then **Simulate one week of orders**. **Campaign results** compares both groups: about $763 in added sales for $211 in discounts.
4. In the order feed at the bottom, press **Send a test order**, then **Send the same order again**. The second one is ignored as a duplicate.

## What it does

| Part | What it does |
|---|---|
| Live intent by category | Counts shoppers who are browsing, warming up or ready to buy |
| Build an offer campaign | Category, lowest score, discount, budget, share held back and channels |
| Who this reaches | The audience, the expected cost, and why other shoppers are left out |
| Campaign results | Orders and sales of both groups, and what the offer added |
| Order feed | Signed test orders, with repeats ignored |

## Why it is built this way

- **Some shoppers get no offer on purpose.** Their sales show what would have happened anyway. With fewer than 10 held back, the report says it cannot tell. Ten is a floor, not proof: there is no significance test, so a small group can still mislead.
- **The budget goes to the strongest intent first.** Shoppers are sorted by score, and the list stops where the expected discount reaches the budget. It caps a forecast. Real discounts can end up higher.
- **A repeated order counts once.** The database refuses a second copy of a delivery id or an order id, and a wrong signature is turned away. The sender must keep the ids stable: a new id is a new order.
- **A campaign code counts only for a shopper who got the offer.** An order from someone held back is stored without the code. It still counts as a sale of the held back group, which lowers the measured effect.

![Campaign results with both groups side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/in-market-offer-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: React] --> S[Express on Node]
  E[(Shopper events in Postgres)] -->|one SQL query| I[Intent score]
  I --> A[Audience, budget and held back group]
  A --> S
  O[Signed orders] --> V[Signature and duplicate check]
  V --> D[(Orders in Postgres)]
  D --> R[Report on both groups] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Server | Express on Node 22 |
| Data | PostgreSQL through `pg`, with plain SQL |
| Tests | Vitest |

## Run it

Needs Node 22 and an empty PostgreSQL database. Starting the app and running the tests both drop and rebuild its tables.

```bash
cd projects/in-market-offer-desk
export DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DATABASE
npm install
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Intent:** a view, comparison, cart or checkout adds 5, 12, 20 or 30 points, and each loses half its weight every 3 days. The weights are set by hand. The score stops at 100.
- **Left out:** shoppers below the score, those who bought in the last 30 days, and those who did not opt in to a chosen channel.
- **Simulated week:** the app decides who buys, and assumes that a discount helps. It shows how the report works, not that offers work. The same shoppers buy each time, so a second campaign in one category can show no orders until you reset.
- **Privacy:** visitors share one set of data, which is rebuilt at each start.
- **Signing key:** read from the environment. Without one, a random key is made at start, and the app signs its own orders with it: **Send a test order**, **Send the same order again** and **Simulate one week of orders**. An empty value counts as a key, and then anyone can sign.
- **Limits:** use whole numbers for the discount. A value such as 12.5 previews but fails at launch.
- **Tests:** cover audience rules, budget, the report, signatures and repeats. The API tests are skipped when no database is set.
- **Not included:** sending messages, sign-in, or more than one brand.
