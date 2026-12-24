# Close Week Unblock Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://close-week-unblock-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

An engineering manager has five working days until bookkeepers close the month, and five
engineers are stuck. This desk ranks who to unblock first, shows what each fix costs, and
shows what still ships before the close.

**Live demo: [close-week-unblock-desk-demo.tanglement.dev](https://close-week-unblock-desk-demo.tanglement.dev)**

The team, the firms and all numbers are invented.

![The ranked queue, firms covered so far, and the options for one blocker](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/close-week-unblock-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Bank feed posts some transactions twice** is first in **Who to unblock first**, and its details are open.
2. Press **Test: look before saving**. The same 12 transactions arrive twice at once, and 12 duplicates are saved. Cash is overstated by $6,020.39.
3. Press **Test: unique key**. The same delivery saves 12 rows and no duplicates.
4. Choose **Unique key on bank transaction id, skip repeats**, write a reason under **Why this one? (the team reads it later)** and press **Decide and unblock**. The header now counts 212 firms covered, and the **Decision log** keeps the reason and the test result.
5. Press **Accounting platform sync hits its rate limit**, choose **Keep waiting for the vendor**, give a reason and press **Decide and unblock**. The **Close plan** marks that work **slips**.

## What it does

| Part | What it does |
|---|---|
| Who to unblock first | Open blockers, ranked by what an hour of the manager's time is worth |
| Retry test | Reproduces the double-posting bug on a real database three ways: no guard, a lookup first, and a unique key |
| Ship options | Two or three fixes per blocker, with days, risk and work owed later |
| Close plan | Each fix and the work behind it, with the day it is done |
| Decision log | What was chosen, why, and the test result |

## Why it is built this way

- **The queue weighs cost, not waiting time.** The score is firms affected, times one plus the days of work queued behind, divided by the hours it takes the manager. The blocker that has waited longest, 31 hours, ranks fourth.
- **The bug is reproduced, not described.** Two transactions deliver the same batch at the same moment. A short pause between the lookup and the save stands in for a slow provider, so the race shows every time.
- **The guard sits in the database.** A lookup seems safe until two deliveries both find nothing. A unique key with an insert that skips repeats lets only one of them save.
- **A decision keeps its reason.** It needs at least 15 characters. For the bank feed bug, the server runs the test again and stores the result beside the reason.
- **Work behind a fix waits for the fix.** The plan books every fix first, then the follow-on work, so nothing shows as done while its blocker is open.

![The retry test: no guard and a lookup first each save 12 duplicates, the unique key saves none](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/close-week-unblock-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page with a Redux store] --> A[Express API]
  A --> P[Ranking and close plan]
  A --> T[Retry test]
  T -->|two transactions at once| D[(PostgreSQL)]
  A -->|TypeORM| D
  S[Sample blockers in data.ts] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 19, `@reduxjs/toolkit`, bundled with esbuild |
| API | Express on Node 22 |
| Data | PostgreSQL 15 through TypeORM |
| Tests | the `node:test` runner against a real PostgreSQL |

## Run it

Needs Node 22 and a PostgreSQL database. TypeORM creates the three tables on start.

```bash
export DATABASE_URL=postgresql://localhost/postgres
npm ci
npm test    # builds first
npm start   # opens on port 8080
```

## Technical details

- **Planning code:** `src/plan.ts` holds the ranking and the close plan as plain functions, tested without a database.
- **The test:** `src/importTrial.ts` sends one batch of 12 in two concurrent transactions, counts what was saved, then deletes its own rows.
- **Checks:** the server refuses an unknown option, a short reason and a second decision on the same blocker.
- **Data:** the blockers are fixed in `src/data.ts`. Only decisions are stored.
- **Privacy:** there is no sign-in, and everyone shares one decision log. Do not type anything private. **Reset sample data** clears it.
- **Tests:** they cover the ranking, the close plan, a double delivery saved all three ways, and the refusals.
- **Not included:** a real bank feed, schema migrations and separate sessions for visitors.
