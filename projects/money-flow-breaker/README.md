# Money Flow Breaker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://money-flow-breaker-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A donor gives $1,000, and it becomes one student's portfolio. One crash at the wrong moment buys it twice, or tells the student "paid" while the money has come back. This tool breaks the code on purpose and shows which breaks go wrong.

**Live demo: [money-flow-breaker-demo.tanglement.dev](https://money-flow-breaker-demo.tanglement.dev)**

The student, the gift and both companies are invented. No money moves.

![The map of every step and every kind of break](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/money-flow-breaker/docs/screenshot.png)

## Try it

1. Press **Show me the worst one**, then **Next** six times. Worker 1 dies after the brokerage did its work. Worker 2 asks again. The brokerage's list shows 2,000.00, our records 1,000.00.
2. There press **Safe version**, then **Go to the end**. Both sides show 1,000.00.
3. Above the map press **Safe version** and switch off **Ask before repeating**. In the row *Charge the gift* only *restart after three days* is red.
4. Press **Kill a real worker**. A separate process gets SIGKILL, another takes over, and the end matches the map.
5. Under **Compare two exports** press **Compare**, or paste your own two lists first.

## What it does

| Part | What it does |
|---|---|
| Map | Four steps, sixteen kinds of break, for the first version, the safe version or your choice of six safeguards |
| One break, step by step | The student's phone, our records and the companies' lists together |
| Needs a person | Questions the safe version leaves open |
| Try every pair | Two breaks in one run |
| Compare two exports | Finds missing, double and different lines |

## Why it is built this way

- **The places are found, not listed.** The first run records each outside call, commit, message and click. A new step brings new cases. A call outside `process.call` stays unseen.
- **A break is a real end.** The worker's code stops, its connection closes, and PostgreSQL rolls back. The next worker knows only the database. Only **Kill a real worker** ends a process; the map uses an invented clock.
- **The companies' lists are the truth.** Each run compares them with our records and with what the student read. A key alone is not enough: one invented company forgets it after 24 hours, the other ignores it. Faults inside a company are not covered.
- **A slow worker is refused.** Its late write has an old version number. A request that arrives after its worker's turn ended still counts.
- **Failures come back small.** When two breaks fail together, each is taken out in turn to find the smaller case. Three at once are not tried.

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
| Page | TypeScript, Next.js 16, React 19, Tailwind CSS |
| API and worker | NestJS, Zod |
| Data | PostgreSQL through Prisma, with migrations |
| Agents | MCP server with the official TypeScript SDK |
| Tests | Vitest against a real PostgreSQL |

## Run it

Needs Node 22.18 and an empty PostgreSQL database.

```bash
export DATABASE_URL=postgres://user:password@localhost:5432/app
npm ci
npm run build
npm run migrate
npm test
npm start    # http://localhost:8080
```

### Your own flow

Wrap it, as in `examples/refund.flow.ts`. This one fails on purpose:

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

```bash
npm pack -w money-flow-breaker      # here, then install that file in your project
npx breaker my.flow.ts --pairs      # exit code 1 and the shortest sequence stop a build
npx breaker mcp my.flow.ts          # the same check for a coding agent
```

## Technical details

- **Privacy:** pasted lists stay in the browser tab. **Reset sample data** removes only your runs, and runs are deleted after an hour.
- **Raw SQL:** jobs are taken with `for update skip locked` and locked with `for update`. Prisma's query API has neither.
- **Shared work:** a finished map is kept, with the time of its run. A run that nobody watches stops after 20 seconds.
- **Limits:** a dispute whose message is lost after day seven is not covered. Bank holidays are unknown.
- **Tests:** named cases with results written by hand, the pairs of the safe version (CI takes a quarter per run), each safeguard switched off, SIGKILL, and two visitors at once.
- **Not included:** sign-in, real companies.
