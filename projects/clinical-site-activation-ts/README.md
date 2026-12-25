# Clinical site activation

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinical-site-activation-ts.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A research study cannot enrol people at a site until that site has a signed contract, ethics
approval, trained staff and working equipment. This app tracks sites through those steps and
books screening visits at the active ones.

**Live demo: [clinical-site-activation-ts.demo.tanglement.ai](https://clinical-site-activation-ts.demo.tanglement.ai)**

The study, the sites and the participants are invented.

![The site pipeline with each site's checklist](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-site-activation-ts/docs/main.webp)

## Try it

The data is shared, so another visitor may have moved these sites already.

1. On **Site pipeline**, set **Show** to training. On site 3, press the "→ active" button. It is refused and names the missing items.
2. Tick staff trained and equipment ready for that site, then press the button again. The site becomes active.
3. Press **edit from another tab** on a row, then tick a box on the same row. You get "version_conflict" and the row reloads.
4. Open **Book a visit**. Type 1 in **Site #** and a few plain letters in **Idempotency-Key**, then press **Book visit** twice.
5. Open **Operations** to see database state, latency by route and the latest audit entries.

## What it does

| Tab | What it does |
|---|---|
| Site pipeline | Lists sites eight at a time with their status, checklist and next move |
| Book a visit | Books a screening visit at an active site, within its daily capacity |
| Operations | Shows migrations, database ping, route latency and recent audit entries |

A site moves from planned to contracting, ethics review (shown as irb review), training and
active. An active site can be paused, and resumed if its items are still ticked.

## Why it is built this way

- **The server refuses a move the rules do not allow.** A move must be the next step, with the checklist items that step needs. Limit: items are checked at the move, so clearing one on an active site leaves it active and bookable.
- **Site changes are checked against a version.** Moves and checklist ticks send the site version in `If-Match`, and the change is refused when it does not match the current one. Limit: booking takes no version, and a reseed sets versions back to 1.
- **A booking key is remembered.** After a booking succeeds, its `Idempotency-Key` sent again with the same details returns the first visit; another site or date is refused. Limit: a reseed deletes stored keys, a day that has passed is refused before the key is looked up, two requests sent at once can fail the second one, and with the key box empty the page makes a new key for each press.
- **Booking checks the day's capacity under a row lock.** The check and the insert share one transaction. Limit: it counts visits, not people, so one participant can hold two places.

![The booking screen with a replayed request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-site-activation-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|bearer token| S[server.ts on node:http]
  S --> H[http.ts: roles, checks, rate limit]
  S --> R[rules.ts: moves and required items]
  S --> D[db.ts] -->|pg| P[(PostgreSQL)]
  D -.no database settings.-> L[(PGlite)]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript run directly by Node.js, `node:http` |
| Page | React, bundled with esbuild |
| Data | PostgreSQL through `pg`, with PGlite when none is set |
| Tests | `node --test` and a type check |

## Run it

Use Node.js 22.18 or a newer 22 release; Node.js 24 also passes the tests. Without database settings it uses PGlite in memory.

**Warning:** each start drops and recreates the `public` schema of the database it is given. Do not point `DATABASE_URL` or `PGHOST` at data you want to keep.

```bash
cd projects/clinical-site-activation-ts
npm install
npm run typecheck
npm test
npm run build:web
npm start   # http://localhost:8080
```

## Technical details

- **Sign-in:** `demo-coordinator` and `demo-viewer` are public demo tokens. The API gives the viewer token a 403 on writes, but the page's **edit from another tab** button sends the coordinator token. This is not real authentication.
- **Input:** routes that read a body refuse more than 8,192 bytes, and SQL uses parameters. Participant is free text, so do not enter a real name.
- **Privacy:** the participant value is stored with the visit and in the audit trail.
- **Rate limit:** a token bucket per client address, taken from the forwarded header when present, so a client can dodge it.
- **Data:** 24 seeded sites. A coordinator can reseed with `POST /api/reset`.
- **Booking window:** today and the next 13 days, counted in UTC.
- **Tests:** tokens, paging, checklist gates, version conflicts, replay, capacity under 8 concurrent bookings, input checks, the rate limiter and the operations output.
- **Not included:** real accounts, and more than one study in the screens.
