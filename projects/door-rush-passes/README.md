# Skip-the-line passes on a busy night

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://door-rush-passes-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A bar sells a fixed number of skip-the-line passes, and everyone buys at once. This app
shows a checkout that holds its limit beside one that does not, and door scanners that
keep admitting people when they lose signal.

**Live demo: [door-rush-passes-demo.tanglement.dev](https://door-rush-passes-demo.tanglement.dev)**

All guests and sales are invented, and no card is charged.

![The two checkouts compared after a rush of buyers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/door-rush-passes/docs/main.webp)

## Try it

1. Press **Run the rush: safe checkout**. It issues 120 passes, with 0 oversold and 0 charged twice.
2. Press **Run the rush: naive checkout**. The same buyers get more passes than the limit, and some are charged twice.
3. Untick **Phone has signal**, press **Buy skip-the-line pass** twice, then tick it again. The two taps become one pass.
4. Untick the signal box for the front door. Show the pass at the front door twice: the second try is refused. Then show it at the side door.
5. Tick the front door box again. The saved scan is sent, and the pass is flagged as used at two doors.

## What it does

The page has three panels.

- **The rush** runs 400 buyers against 120 passes. One in four sends the same purchase twice. A table shows the result and answer times.
- **A guest's phone** buys a signed pass.
- **The door scanners** check that pass at two doors and queue scans made offline.

## Why it is built this way

- **One transaction claims the purchase key and a seat.** A retry with the same key gets the same pass back while the night is kept, about an hour. Limit: the charge is a 15 ms pause that cannot fail, and it comes after the pass is saved.
- **A tap reuses the key of a purchase still waiting.** Limit: the first answer to arrive clears the key, so a later tap can start a second purchase while another is unanswered. Reloading loses the key.
- **A scanner can check a pass with no signal.** It verifies an ECDSA P-256 signature with the public key. Limit: offline it does not check which night the pass is for.
- **The naive checkout is kept for comparison.** It checks, charges, then writes, with no retry key. Limit: it is one of several ways to get this wrong.

![A pass flagged at two doors after the front scanner reconnects](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/door-rush-passes/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page: phone and door scanners] --> A[Next.js route handlers]
  B -. offline check .-> K[Public key]
  A --> S[Checkout and door records]
  S --> D[(PostgreSQL)]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15 route handlers, React 19 |
| Data | PostgreSQL, through `pg` |
| Passes | Web Crypto signatures |
| Tests | Vitest |

## Run it

Use Node 22 and a PostgreSQL database. From the repository root:

```bash
cd projects/door-rush-passes
npm ci
export DATABASE_URL=postgresql://user:password@localhost:5432/dbname
npm test
npm run typecheck
npm run dev
```

Then open http://localhost:3000.

## Technical details

- **Capacity:** a rush has 120 passes to sell. A night opened from the page has 200.
- **Cleanup:** a rush that finishes deletes its own records. Later requests delete nights more than an hour old.
- **Rushes:** one server process runs them one at a time.
- **Pool:** 8 database connections, so the answer times include waiting for one.
- **Access:** there is no sign-in. Anyone who can reach the server can buy, scan or start a rush.
- **Tests:** 5 tests. Without `DATABASE_URL`, the 4 that need a database are skipped.
- **Not included:** payments, accounts, a real scanner or camera.
