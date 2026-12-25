# Storefront Sync and Checkout Ledger

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://storefront-sync-checkout-ledger-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A marketplace sells goods that brands keep in their own online stores, so prices and stock
change under it, payment replies get lost and shoppers return things. This app has a shopper
view and a back office that show the money and the catalog through each of those.

**Live demo: [storefront-sync-checkout-ledger-demo.tanglement.dev](https://storefront-sync-checkout-ledger-demo.tanglement.dev)**

All brands, shoppers and money are invented.

![Shopper app beside the money check after a lost payment reply](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storefront-sync-checkout-ledger/docs/main.webp)

## Try it

1. Press **Reset sample data**. Keep **Use store credit** ticked, press **Add** twice on the stoneware mug, set **Payment network** to **Charges, then the reply is lost** and press **Pay**. The order is unknown and **Money check** shows the provider holding $34.00 more than the ledger.
2. Press **Pay** again: it is the same payment, so nothing new is charged. Press **Reconcile**: the order becomes paid and the two totals agree.
3. Press **Refund 1** on that order. $22.00 goes back to the card and $1.10 of reward is taken back.
4. Press **Clear cart**, set **Payment network** to **Works** and add the sand canvas tote. Press **Brands change their stores**, then **Sync catalog**: a new option appears, a candle sells out, a late update is ignored and a zero price is refused. Press **Pay**: the price changed, so nothing is charged.
5. Press **Two shoppers buy the last one**. One order is paid and the other is told there is none left.

## What it does

| Part | What it does |
|---|---|
| Shopper app | Items, cart, store credit and payment, with a choice of how the network behaves |
| Money check | The provider's total beside the ledger's total |
| Orders, payments and refunds | The latest orders with their status, part refunds and reconciliation |
| Brand stores and catalog sync | Changes in the brands' stores and what the sync did with the latest ones |
| Credit ledger | The newest money movements, line by line |

![The sync results with a refused price and a late update](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storefront-sync-checkout-ledger/docs/after.webp)

## Why it is built this way

- **The database holds the money rules.** Prices must be above zero, stock cannot go negative and a payment key makes one order. The limit: a changed cart gets a new key, so two carts are two orders.
- **Ledger lines cannot be updated or deleted.** A trigger refuses both, and each entry has to add to zero. The limit: a reset, a restart, or the next button press on a very long ledger clears the whole set.
- **A lost card payment reply leaves an unknown order.** Stock and credit stay held until you reconcile with the provider. The limit: the provider is simulated, reconciling is a button, and an order paid fully by store credit calls no provider.
- **A late row or a zero price does not undo the good rows.** Each row is applied by version number inside its own savepoint. The limit: an error other than a broken value or a duplicate stops the whole sync.
- **A refund takes back its reward without a negative balance.** The limit: this is for one invented shopper.

## Architecture

```mermaid
flowchart LR
  W[React page] --> A[Node HTTP API]
  A --> C[Checkout and refunds]
  A --> S[Catalog sync]
  C --> P[Simulated payment provider]
  C --> D[(PostgreSQL)]
  S --> D
  P --> D
```

## Stack

| Part | Used |
|---|---|
| Server | Node 22 HTTP API in TypeScript |
| Page | React 18, built with esbuild |
| Database | PostgreSQL 15 with the pg client and hand written SQL |
| Tests | Node test runner against a real database |

## Run it

You need Node 22 and a PostgreSQL 15 database that can be wiped, since start and tests empty its tables.

```sh
cd projects/storefront-sync-checkout-ledger
export DATABASE_URL=postgresql://postgres@localhost:5432/postgres
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Schema:** the shop tables, money rules and triggers are one file in `migrations/`.
- **Data:** visitors share it. It resets on restart, on **Reset sample data** and on the next action once the ledger passes 2000 lines.
- **Tests:** split payment, repeated payment keys, the last unit, lost and declined payments, part refunds, spent reward, ledger rules, catalog sync and the HTTP API.
- **Not included:** a real payment provider or brand store, sign-in, a phone app and search.
