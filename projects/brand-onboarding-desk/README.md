# brand-onboarding-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://brand-onboarding-desk-demo.tanglement.dev

![what to do this week and campaign results](docs/screenshot.png)

An online brand that has just joined a marketing platform wants to know one thing: which of its ads bring customers worth paying for. This demo imports the store's orders and the ad spend, works out what each new customer cost, and lists what to do this week with a button for each item. The brand, customers, orders and platforms are invented.

## Try it

1. Press **Start over**, then **Import Shopify orders**. The first card reads **Connected** with the order count and sales for the last 30 days.
2. Press **Import ad spend**. **What to do this week** appears with four actions, above **Campaign results, last 30 days**.
3. Press the first **Pause campaign** (“Towels: broad audience”). Its row changes to **Paused** and the action leaves the list.
4. Press **Add tracking tag**. “Brand name keywords” changes from **Not tracked** to **Waiting for orders**.
5. Press **Sync Shopify again** and **Sync ads again**. **What happened** shows 0 new orders and 10 campaign days restated by the platform, so nothing was counted twice.

## Why it is built this way

- A campaign is judged on profit from a new customer's first order, not on sales. A campaign can sell plenty and still lose money.
- A link with no tag is reported as not tracked, not as failing. The same applies just after a tag is added: no orders yet is not evidence.
- Both imports are safe to repeat. Shopify orders are stored once by id, and each page is saved with its cursor, so a stopped import resumes. Ad platforms restate recent days, so spend is replaced, never added.
- An action writes to the ad platform first and records only what the platform confirms.

## Technical details

- TypeScript throughout: React 18 built with Vite, and an Express API on Node 22.
- PostgreSQL 15 with parameterised SQL.
- The Shopify and ad platforms are stand-ins inside the app. Each answers in its own shape: pages with a cursor and one "too many requests" reply for the store, decimal strings from one ad platform and millionths of a dollar from the other.
- One Docker image that starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data is rebuilt on each start, and visitors share it.
- Tests (Vitest, run in CI): money parsing, verdict rules, and the API against a real PostgreSQL, including a resumed import, repeated syncs and each action.
- Not included: real platform accounts and sign-in, more than one brand, sending messages.

```sh
docker build -t brand-onboarding-desk . && docker run -p 8080:8080 brand-onboarding-desk
```
