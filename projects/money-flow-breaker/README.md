# Money Flow Breaker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://money-flow-breaker-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![NestJS 12](https://img.shields.io/badge/NestJS-12-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A donor gives $1,000, and it becomes one student's portfolio. If a server crashes at the wrong moment, the portfolio is bought twice, or the student reads "paid" while the money has come back. This tool breaks the code in every place it can break and shows which breaks go wrong.

**Live demo: [money-flow-breaker-demo.tanglement.dev](https://money-flow-breaker-demo.tanglement.dev)**

The student, the gift and both companies are invented. No money moves.

![The map of every step and every kind of break](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/money-flow-breaker/docs/screenshot.png)

## Try it

1. Press **Show me the worst one**, then **Next**. Worker 1 dies after the brokerage did its work. Worker 2 asks again. The brokerage's list shows 2,000.00, our records 1,000.00.
2. In the same panel press **Safe version**, then **Go to the end**. Both sides show 1,000.00.
3. Above the map press **Safe version** and switch off **Ask before repeating**. The whole map runs again. In the row *Charge the gift* only *restart after three days* is red.
4. Press **Kill a real worker**. A separate process gets SIGKILL, another takes over, and the result is the same as in the map.
5. Under **Compare two exports** press **Compare**, or paste your own two lists first.

## What it does

| Part | What it does |
|---|---|
| Map | Four steps, sixteen kinds of break, for the first version, the safe version or your own choice of six safeguards |
| One break, step by step | The student's phone, our records and the companies' lists, moving together |
| Needs a person | Questions the safe version will not decide alone |
| Try every pair | Two breaks in one run, with a counter |
| Compare two exports | Finds lines that are missing, twice or different |

## Why it is built this way

- **The places are found, not listed.** The first run records every outside call, commit, message and click. The cases are made from that record. Add a step, and new cases appear.
- **A break is a real end.** The worker's code never continues, not even a `catch`. Its connection closes, so PostgreSQL rolls back. A new worker knows only what is in the database.
- **The companies' lists are the truth.** Every run compares them with our records and with the words the student read. A key alone is not enough: one invented company forgets it after 24 hours, the other ignores it.
- **A slow worker cannot spoil the result.** Its late write carries an old version number and is refused.
- **Failures come back small.** When two breaks fail together, each is taken out in turn, and the smaller case is reported.

![Three columns at the moment the portfolio is bought twice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/money-flow-breaker/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> W[Next.js page]
  W -->|/api| N[NestJS API]
  N --> K[Breaker package]
  C[npx breaker and MCP server] --> K
  K --> F[Gift flow]
  F --> P[(PostgreSQL)]
  F --> S[Two invented companies]
  N -->|starts and kills| R[Worker process]
  R --> P
  R -->|HTTP| S
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, Next.js 16 (App Router), React 19, Tailwind CSS |
| API and worker | NestJS 12, Zod |
| Data | PostgreSQL through Prisma 7, with migrations |
| Agents | MCP server with the official TypeScript SDK |
| Tests | Vitest against a real PostgreSQL |

## Run it

Needs Node 22.18 or newer and an empty PostgreSQL database.

```bash
export DATABASE_URL=postgres://user:password@localhost:5432/app
npm ci
npm run build
npm run migrate
npm test
npm start    # http://localhost:8080
```

### Your own flow

Install the package in your project: `npm pack -w money-flow-breaker` here, then `npm install` with that file there. Wrap the flow, as in `examples/refund.flow.ts`:

```ts
import { defineFlow } from 'money-flow-breaker';

export default defineFlow({
  name: 'Refund',
  open(env) {
    const db = { sent: false }; // your tables
    const bank: string[] = []; // a stand-in that remembers what it did
    const row = () => ({ reference: 'refund-1', date: '', cents: 2500, status: 'done' });
    return {
      due: () => (db.sent ? null : env.now()),
      async work(worker) {
        await worker.call('refund/send the money', () => bank.push('refund-1'));
        await worker.commit('refund/write it down', () => (db.sent = true));
        return true;
      },
      view: () => ({
        told: { text: db.sent ? 'Refunded' : 'In progress', done: db.sent ? 'refund-1' : null },
        ours: db.sent ? [row()] : [],
        theirs: bank.map(row),
        questions: [],
        finished: db.sent,
      }),
    };
  },
});
```

`npx breaker my.flow.ts --pairs` ends with exit code 1 and the shortest sequence, so it can stop a build. This example fails on purpose. `npx breaker mcp my.flow.ts` offers the same check to a coding agent.

## Technical details

- **Privacy:** pasted lists stay in the browser tab. Runs belong to a random browser id. **Reset sample data** removes only yours, and rows older than an hour are deleted.
- **Raw SQL:** taking a job needs `for update skip locked`, which Prisma's query API does not have.
- **Limits:** three breaks at once are not tried. A request that arrives after its worker's turn ended, or a dispute whose message is lost after day seven, is not covered. Bank holidays are unknown.
- **Tests:** named cases with results written by hand, every pair of the safe version, each safeguard switched off, SIGKILL over HTTP, and two visitors at once.
- **Not included:** sign-in, real companies, legal or compliance advice.
