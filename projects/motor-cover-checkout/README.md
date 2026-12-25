# Motor cover checkout

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://motor-cover-checkout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A driver buys car insurance on their phone. The money leaves the card, then something breaks,
and the driver may have paid without being covered. This demo sells a policy from quote to
cover and shows how such a failure is found and finished, with cover or with a refund.

**Live demo: [motor-cover-checkout-demo.tanglement.dev](https://motor-cover-checkout-demo.tanglement.dev)**

All names, insurers and money are invented.

![The checkout with one buyer who paid and is not covered](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/motor-cover-checkout/docs/main.webp)

## Try it

1. Press **Reset sample data**. The banner shows 1 paid without confirmed cover: Mei Ling Wong paid and the insurer timed out.
2. Press **Run recovery**. The banner drops to 0. The list under "What happened" shows the policy being issued.
3. Under "New buyer" press **Get quotes**, then **Choose** next to Kapas Takaful, then **Check identity**.
4. Under **What goes wrong** pick "Payment notice is lost" and press the Pay button. The card is charged but the order still reads ID checked. Press **Run recovery** and it reads Covered.
5. Repeat step 3 with another insurer, pick "Insurer is down", pay, then press **Run recovery** twice. After the third attempt the order reads Refunded.

The demo is shared, and names you type can be seen by other visitors.

## What it does

| Part | What it does |
|---|---|
| Get quotes | Prices four insurers from the car value and claim-free years |
| Check identity | A stand-in check; an ID ending 0000 waits for review |
| Approve identity | Releases an order that is under review |
| Reset sample data | Deletes the orders and puts the three sample orders back |

## Why it is built this way

- **The payment notice is only a hint.** Recovery compares the gateway's charges with the orders, so a lost notice is still found. Limit: it runs when someone presses the button; there is no scheduler.
- **A double click does not charge twice.** One charge and one policy per order are database keys, and the order row is locked while its state changes. A repeated notice is ignored.
- **One caller at a time asks the insurer about an order.** A 30 second lease is taken and no row lock is held during the call. If the caller dies, the lease runs out. Limit: a call longer than 30 seconds could be joined by another.
- **A timeout means unknown, not failed.** While attempts remain, the next one asks with the same order id. When three attempts end without cover, any policy is cancelled and the money refunded.

![An order that ended in a refund, with each step listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/motor-cover-checkout/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page] --> A[Node HTTP API]
  A --> C[Checkout workflow]
  C --> D[(PostgreSQL)]
  C --> G[Stand-in payment gateway]
  C --> I[Stand-in insurers]
  G -->|signed notice| C
  R[Run recovery] --> C
```

## Stack

| Part | Choice |
|---|---|
| Server | Node HTTP server, TypeScript |
| Page | React, bundled with esbuild |
| Data | PostgreSQL through pg, parameterised SQL |
| Tests | node --test |

## Run it

Needs Node 22 and a PostgreSQL database you can empty.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/motor-cover-checkout
export DATABASE_URL=postgresql://user@localhost/dbname
npm ci
npm run build
npm test
npm start      # http://localhost:8080
```

## Technical details

**Privacy.** The ID number is kept as a keyed hash and the last four digits. Driver names and plates are kept, and the page shows the newest 25 orders to visitors.

**Limits.** There is no sign-in: any visitor can approve an identity, run recovery or reset the data. The demo stops taking new orders at about 500, until a reset.

**Records.** Each step listed under an order is stored in the database and logged as one JSON line. `/metrics` reports the four checks in the banner.

**Tests.** They cover pricing and state rules, a double click on Pay, a lost notice, an insurer timeout, the refund after three attempts and a forged notice.

**Not included.** Real providers, rate limits and schema migrations.
