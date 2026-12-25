# Ticket orders that wait out a service outage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://app-order-integrations.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)](https://fastify.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A ticket app relies on other companies to charge the card, email the ticket and send a
push notification. When one of them is slow or down, buyers see errors or pay twice. This
backend saves the order first and delivers each step when the service can take it.

**Live demo: [app-order-integrations.demo.tanglement.ai](https://app-order-integrations.demo.tanglement.ai)**

All buyers and money are invented.

![Three outside services with one falling behind, sales controls and totals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/app-order-integrations/docs/main.webp)

## Try it

The demo is shared, so another visitor's clicks can change what you see.

1. Press **Reset demo**. Under **Ticket email** choose **Down**, then press **Buy a ticket**. The buyer is confirmed while the email waits. After about 8 seconds the card says "Falling behind".
2. Press **Write client update** for a short status note. Then choose **Working** under **Ticket email**, and after a few seconds nothing is waiting.
3. Under **Payments** choose **Works, reply gets lost**. Tick **Old way: call services during checkout** and press **Buy a ticket**. Checkout fails, and "buyers charged twice" goes up by one.
4. Untick it and press **Buy a ticket**. The buyer is confirmed. After a few seconds choose **Working** under **Payments**: that order is charged once, and "repeat calls the services ignored" goes up.
5. Choose **Slow** under **Ticket email** and press **Sell 100 at once**. Tick the old way and press it again. Compare the two checkout times.

## What it does

| Part | What it does |
|---|---|
| Outside services | Set payments, email or push to working, down, slow or losing its reply |
| Sell tickets | Buy one, buy 100, mistype an email, or switch to the old way |
| Tell the client | A status note built from the app's own records |
| Latest orders | Each order's steps and charges, with cancel and email fix buttons |

## Why it is built this way

- **The order and its first step are saved together.** One database transaction writes both, and a worker makes the calls later. Limit: the old way, kept for comparison, saves no step and calls the services inside checkout.
- **A retry from the queue carries the same key.** A service that honours it does the work once, even when its reply was lost. Limit: delivery is at least once, so a service that ignores the key can charge again.
- **An outage slows the retries down.** The delay grows up to a cap, and after three failures without a success the worker tries that service one step at a time. Limit: a queued step has no attempt limit.
- **A cancel during an unclear queued charge ends in a refund.** The worker keeps retrying a charge that got a server error or no reply, and queues the refund once the charge goes through. Limit: while payments stay down, both wait.

![The order table with a failed old-way checkout charged twice and queued orders charged once](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/app-order-integrations/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[Fastify app]
  A -->|order and first step| D[(PostgreSQL)]
  W[Worker] -->|claims due steps| D
  W -->|HTTP with a key| O[Stand-in payment, email and push services]
  A -->|old way: HTTP, no key| O
  O --> D
```

## Stack

| Layer | Choice |
|---|---|
| Backend | TypeScript on Node.js with Fastify |
| Data | PostgreSQL through `pg`, with query parameters |
| Page | HTML and JavaScript, no framework |
| Tests | `node:test` against a real PostgreSQL |

## Run it

Needs Node.js 22 and an empty PostgreSQL database. The app and the tests delete the orders in it.

```bash
export DATABASE_URL=postgres://localhost:5432/shop
cd projects/app-order-integrations
npm ci
npm test
npm start
```

Then open http://localhost:8080. `npm test` builds the code that `npm start` runs.

## Technical details

- **API:** `POST /api/orders` takes `buyer`, `email`, `cents` and an optional `Idempotency-Key` header.
- **Queue:** a table claimed with `for update skip locked`.
- **Services:** the three are stand-ins inside the same process, called over HTTP.
- **Docker image:** it starts its own PostgreSQL when `DATABASE_URL` is empty or unset. Each start of the app deletes the orders and adds four new ones.
- **Limits:** a purchase that would take the demo past 1,500 orders is refused. Purchases made at the same moment can go over.
- **Tests:** they cover repeated requests, bad input, outside calls to the stand-ins, lost replies, an outage, a half-sent step, a refused address, cancel and refund, and the double charge of the old way.
- **Not included:** sign-in, real vendor accounts, webhooks from vendors and schema migrations.
