# Change orders against the bid

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://change-order-bid-reconciler.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![Prisma](https://img.shields.io/badge/Prisma-2D3748?logo=prisma&logoColor=white)](https://www.prisma.io/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

On a construction job, extra work often gets built before anyone writes the change order.
Until it is written and approved, the builder may not be paid for it. This app turns a field
note into a priced change order and shows which bid lines have run over.

**Live demo: [change-order-bid-reconciler.demo.tanglement.ai](https://change-order-bid-reconciler.demo.tanglement.ai)**

The job, its quantities and prices are invented. There is no sign-in, and visitors share one job.

![The bid table with two lines over, above a box for a field note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/change-order-bid-reconciler/docs/main.webp)

## Try it

1. Press **Reset sample job**. The drywall line shows 58 sheets over the bid.
2. Press **Drywall overrun**, then **Read note**. It becomes 58 more sheets, priced at the bid rate.
3. Press **Log as change order**. The drywall line changes to awaiting approval.
4. Press **Approve** on the new change order. Its money moves from waiting to approved changes.
5. Press **Wrong unit**, then **Read note**. It is not priced: the note is in square feet and the line is bid in cubic yards.

## What it does

| Part | What it does |
|---|---|
| Original bid | Original bid, approved changes, money waiting, and work installed without approval |
| Bid table | Bid, approved, installed and over quantities for six lines, with a status |
| Field note | Five sample notes or your own, read into a bid line and a quantity |
| Change orders | Each order with its note, and approve or reject while it is pending |

## How the AI is kept honest

- **The model proposes two things.** It picks a bid line and a quantity. The price is the quantity times the bid rate, done in code.
- **The quantity must be written in the note.** Code looks for the number as digits. A number written as a word is not found. Code does not check that the model chose the right line.
- **A rules reader is the fallback.** It takes over if no model is set, or the model is down, unusable or fails the check, and the screen says why. It matches keywords, one bid line per note.
- **A new change order waits for a person.** It starts as pending until someone presses **Approve** or **Reject**. A rejection needs a reason of at least five characters.

![A field note read into a priced change order, with the reader named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/change-order-bid-reconciler/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[Next.js API routes]
  A -->|optional| M[Model gateway]
  M --> C[Check against the note]
  A --> R[Rules reader]
  R --> C
  C --> A
  A --> D[(PostgreSQL through Prisma)]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 16, React 19 |
| Data | PostgreSQL through Prisma |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, or none |
| Tests | Vitest, on the reader and the reconciliation |

## Run it

Needs Node 22 and an empty PostgreSQL database.

```bash
export DATABASE_URL=postgresql://user:password@localhost:5432/app
npm ci
npx prisma generate
npx prisma db execute --file prisma/migrations/0001_init/migration.sql --schema prisma/schema.prisma
npm test
npm run dev    # http://localhost:3000
```

## Technical details

- **Statuses:** a line is over, awaiting approval when pending orders cover the excess, near the limit from nine tenths of what is authorized, or on bid.
- **Removals:** a word such as "deleted" or "omit" in the note makes the quantity negative.
- **Checked again:** logging an order runs the same check on the server.
- **Limits of the demo:** one sample job, installed quantities are seeded. A note is cut at 500 characters.
- **Data:** one approved change order is there from the start.
