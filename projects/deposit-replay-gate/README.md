# Blocking a release that would get balances wrong

[![Live demo: not running](https://img.shields.io/badge/live_demo-not_running-lightgrey)](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/deposit-replay-gate/README.md#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![MongoDB](https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/)

A money app hears about deposits from a banking partner. The partner can send one deposit twice or cancel it before sending it, and two card payments can land together. This page replays that traffic against a build of the deposit code and reports the release as blocked if a balance comes out wrong.

**Live demo: [not running now, see Run it](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/deposit-replay-gate/README.md#run-it)**

All accounts and events are invented.

![A blocked release with the wrong balance for each case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deposit-replay-gate/docs/main.webp)

## Try it

Start the app as shown under Run it, then open http://localhost:8080.

1. Leave the four boxes under `Build under test` empty and press `Replay partner traffic`. The banner says "Release blocked: 4 of 4 cases leave a customer with the wrong balance."
2. Tick `Apply each partner event once` and replay. The first case shows PASS and the banner counts 3 of 4.
3. Tick `Remember early reversals`, `Read amounts exactly` and `Check the balance while spending`, then replay. The banner reads "Release ready: every balance matches the bank."
4. Read `Recent replays`: each run with its safeguards, failures and decision.
5. Press `Send an unsigned deposit`. You see "401 bad signature: nothing was credited."

## What it does

The app is one page.

| Part | What it does |
|---|---|
| `Build under test` | Four safeguards you switch on or off |
| `What each case did to the balance` | What the partner sent, the right balance, the balance the build gave and the outcome of each delivery |
| `Recent replays` | The last 8 runs, shared by visitors |
| `The partner webhook` | Sends a deposit with no signature |

## Why it is built this way

- **Database filters guard the writes.** Apply once and check the balance while spending are part of the balance update itself, and a held deposit is refused by the same filter. The limit: a copy that arrives after the first was saved is refused even with the safeguard off, so the case sends copies together.
- **The replay stages the collision.** Deliveries that arrive together all read before any of them writes. The limit: there are four fixed cases, each on a temporary account.
- **Amounts can be read as whole pence or cents.** The exact reader takes up to two decimals without floating point. The limit: a signed amount such as "abc" gets a server error, not a clean refusal.
- **The release settings are replayed in CI.** `release.json` says which safeguards are on, and `npm run eval` fails if a case is wrong. The limit: it covers these four cases only.

![The same cases passing with the safeguards on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deposit-replay-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] --> A[Express server]
  B[banking partner events] --> A
  A --> H[deposit handler]
  H --> D[(MongoDB)]
  C[release.json] --> E[eval command] --> H
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript on Node.js |
| Server | Express |
| Database | MongoDB |
| Screen | React, bundled with esbuild |

## Run it

Tried on Node.js 22; the manifest asks for 22.18 or newer. You also need the npm registry and MongoDB 7 on port 27017. `npm test` empties the database in `MONGO_URL`, or `gate_test` when it is unset.

```bash
cd projects/deposit-replay-gate
npm ci
npm run build:web
npm test
npm run eval
npm start   # http://localhost:8080
```

## Technical details

**Webhook.** `POST /v1/partner/events` takes a JSON event with an HMAC-SHA256 signature in `x-partner-signature`. Set `PARTNER_SECRET` to a long value; when unset, a random one is made at start.

**Queue consumer.** The code also has a consumer for batches of queued events that reports back only the failed messages. The `infra` folder describes a queue, a dead-letter queue and an alarm for it; its test checks the generated template, and the demo does not use it.

**Reversals.** Once a deposit is in, a reversal's amount is taken as sent, and a second reversal under a new event id takes the money again.

**Privacy.** There is no sign-in. Anyone who can reach the page can run a replay and see the recent runs.

**Data.** Set `MONGO_URL` to use another database. The container start script empties its own database each time.

**Tests.** `npm test` covers each safeguard on and off, the signed webhook, the replay API, the queue consumer and amount parsing.

**Not included.** A real banking partner, user accounts, currency conversion or card reversals.
