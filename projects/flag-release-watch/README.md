# Flag release watch

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flag-release-watch-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A developer turns a new feature on for some users and needs two answers: did it break
something, and is anyone using it? This app answers both for three features of an online
shop, and shows a switch-off reaching the running apps.

**Live demo: [flag-release-watch-demo.tanglement.dev](https://flag-release-watch-demo.tanglement.dev)**

The shop, its users and its traffic are invented.

![Three feature flags on one screen, the new checkout page marked broken](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flag-release-watch/docs/main.webp)

## Try it

1. Press **Reset demo**. The card **New checkout page** reads "Broken": users who have the feature hit errors far more often than users who do not. **One-tap reorder button** is healthy but rarely used.
2. On **New checkout page**, press **Turn off**. Under **Did every app get the change?** a new row shows 40 of 40 received. The red chart line for users with the feature gets no new points.
3. Press **Cut 10 clients off for 6 seconds**, then straight away press **Turn on**. The new row shows 30 of 40. A few seconds later it shows 40 of 40, with 10 under **Caught up after reconnect**.
4. Under **The SQL behind those numbers, for your warehouse**, set **Warehouse** to **BigQuery**. The same query is rewritten with `SAFE_DIVIDE`, `COUNTIF` and `APPROX_QUANTILES`.
5. Press **Run SQL checks**. Six lines read "Pass".

## What it does

| Part | What it does |
|---|---|
| Flag cards | Turn a flag on or off, set its rollout while it is on, and compare users with and without the feature |
| Turn off broken flags automatically | A checkbox that switches off a flag once it is judged broken |
| Did every app get the change? | The last four changes and how many of the 40 simulated clients applied each. A client sent the full set of flags is not counted |
| The SQL behind those numbers | The query written for seven database engines, with checks that run on the built-in one |
| Reset demo | Restores the starting flags and builds two minutes of new traffic |

## Why it is built this way

- **A flag needs a sample before it is called broken.** It needs at least 100 users with the feature and 100 without, a z score above 2.58 between the two error rates, and an error-rate gap above roughly 2 points. The limit: it looks at the last minute only, and a real fault with a smaller gap is not marked.
- **A dropped client catches up from where it stopped.** Once reconnected, a client is sent the changes after the last number it saw. The limit: the server keeps the last 100 changes in memory. A client that reconnects further behind, or with a number from before a reset or restart, is sent the full set of flags instead.
- **A missed change keeps serving the old feature.** Each new simulated visit is decided by one client's own copy of the flags, so a client that is cut off goes on showing the feature after you turn it off. The limit: the clients are simulated inside the server process.
- **Values placed into the SQL are checked first.** The query builder writes values straight into the text, so a flag key may hold only lower-case letters, digits and hyphens, and times must be whole numbers. The limit: this covers the values passed to the three query functions, not SQL you edit after copying it.

![The delivery table while ten clients are cut off and catching up](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flag-release-watch/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser, React] -->|state every second, button presses| N[Node server]
  N --> F[Flag store]
  F -->|server-sent events| C[40 simulated SDK clients]
  C -->|simulated visits| E[(SQLite events, in memory)]
  Q[Query builder] --> E
  E --> V[Verdict rule] --> N
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22 |
| Screen | React 18, built with Vite |
| Data | SQLite built into Node, held in memory |
| Tests | `node --test`, plus `pg` for the Postgres checks |

## Run it

Use Node 22, at least version 22.13.

```bash
cd projects/flag-release-watch
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in. Flags and events are held in memory and are lost when the server stops.
- **Data:** traffic is simulated. Checkout is written to fail more often with its flag on, reorder to be rarely used, and search suggestions to be healthy. Events older than about two minutes are deleted.
- **Tests:** the SQL checks on SQLite, the generated SQL for the seven engines, replay after a dropped connection over a real socket, the verdict rule and the HTTP API. The Postgres test runs only when `DATABASE_URL` is set.
- **Not included:** a durable event pipeline or a second server. The delivery times shown are inside one process. The BigQuery, Snowflake, PrestoDB, ClickHouse and MySQL queries have not been run against those engines.
