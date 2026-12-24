# License renewal desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://license-renewal-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A state office renews professional licenses, checks each one with the licensing board and charges
a fee. When the payment system is slow to answer, a retry can charge someone twice. This desk shows
that fault happening, and the fix that stops it.

**Live demo: [license-renewal-desk.demo.tanglement.ai](https://license-renewal-desk.demo.tanglement.ai)**

The licensees, license numbers and charges are invented.

![The renewal queue beside the charges in the finance system](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/license-renewal-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Check license** on the first renewal. It passes. Do the same on the second: it is sent back, with 18 training hours where 24 are required.
2. Set **Finance system** to `Saves the charge, reply is lost` and **Payment handler** to `Before the fix`. Press **Approve and charge** on the first renewal. Two charges appear.
3. Press **Reset sample data** and check the first renewal again. Set **Finance system** as before, leave the handler on `After the fix`, and press **Approve and charge**. One charge appears.
4. Press **Fill from a sample paper form**, then **Submit renewal**. The email is marked as wrong. Correct it and submit again.
5. Press **Measure old query**, then **Measure new query**. Both return the same rows, one with hundreds of statements and one with a single statement.

## What it does

| Part | What it does |
|---|---|
| Renewal queue | The five current renewals with their status, and buttons to check and to charge |
| Charges in the finance system | What finance recorded for each renewal, and a warning when someone was charged twice |
| Calls to outside systems | The last 12 calls to the board and finance, and the answer to each |
| New renewal | A form that marks the fields that are wrong |
| Slow queue investigation | The old and the new way to load the queue, timed side by side |

## Why it is built this way

- **A retried payment is charged once.** Retries of a renewal carry the same key, and the finance side stores one charge per key. It holds only with the fixed handler and a finance system that honors the key: with the old handler the demo charges twice.
- **A double click starts one payment.** The renewal is claimed in the database before finance is called. There is no recovery for a server that stops in the middle of a payment: a restart brings the sample data back.
- **No answer from finance means no approval.** After three attempts the renewal goes back to checked, and the page says so. If finance saved the charge and all three replies were lost, the page would still say nothing was approved, and a later retry would find the charge by its key.
- **The queue loads with one statement.** The old way asked for the last note of each renewal separately. It still loads the whole list, with no paging, so a much longer list would need more work.

![One charge after a lost reply, with the retry in the call list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/license-renewal-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[Express API]
  A --> P[(PostgreSQL)]
  A -->|license number| L[Stand-in licensing board]
  A -->|charge with a key, up to three tries| F[Stand-in finance system]
  L --> P
  F --> P
```

## Stack

| Layer | Choice |
|---|---|
| Screen | TypeScript, React 18, Vite 6 |
| API | Node 22, Express, input checked with Zod |
| Data | PostgreSQL through `pg`, SQL written by hand |
| Tests | Vitest and Supertest against a real database |

## Run it

Needs Node 22 and an **empty** PostgreSQL database: the tests and the app drop and refill their tables on start. The page opens on port 8080.

```bash
export DATABASE_URL=postgresql://postgres@localhost:5432/renewals
npm ci
npm test
npm run build
npm start
```

## Technical details

- **Privacy:** there is no sign-in, and visitors share the same records. Do not enter real people.
- **Data:** 5 open renewals and 240 past ones, created by code. A restart or a reset brings them back.
- **Rules:** the license has to be active, the name has to match the board, and the training hours have to reach the number for that license type. A license can have one open renewal.
- **Limits:** the page hides license numbers that start with RN-2, which it keeps for past records, so a new renewal with such a number is saved but not shown.
- **Tests:** 12 tests cover the form, the license check, the payment cases, the double click and the queue query.
- **Not included:** a real board or payment system, refunds, sign-in, and notices to licensees.
