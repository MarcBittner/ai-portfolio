# One order service shared by three companies

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tenant-scoped-event-api.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
![Node 22](https://img.shields.io/badge/Node_22-339933)
![PGlite](https://img.shields.io/badge/PGlite-4169E1)

When several companies share one back end, one of them must not see another's orders. This
demo takes the company from a signed token, posts orders to a ledger through a retrying
queue, and lets you try to cross the line.

**Live demo: [tenant-scoped-event-api.demo.tanglement.ai](https://tenant-scoped-event-api.demo.tanglement.ai)**

The companies, orders and tax rates are invented. There is no password: the page hands you a token for whichever company you pick.

![A token, an order sent twice and a refused read](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-scoped-event-api/docs/main.webp)

## Try it

1. Pick Harbor Fuel and press **Get a token**. The token's claims appear: issuer, audience, company, scope and expiry.
2. Press **Send order (key demo-1)**. It sends the order twice with one key, and both answers carry the same order.
3. Press **Read order 1 with this token**. It asks for an order your company does not own and gets 404. Then **Change the tenant inside the token** gets 401.
4. Pick Tidewater Oil, get a token and **Send with a new key**. If both answers are replays, press it again. Press **Run the worker**, then **Wait 31 seconds**, four times. The event fails three times and then moves to **My dead letters**.
5. Press **Check the faithful port**, **Check a port that truncates** and **Run every check**.

## What it does

| Part | What it does |
|---|---|
| Sign in as a tenant | Issues a signed token, with a read-only option |
| Create an order | Stores the order once per company and key, and publishes an event |
| The queue and the worker | Posts three ledger lines, retries failures, parks dead letters |
| Stored procedure moved to PostgreSQL | Compares the PostgreSQL function with a TypeScript copy |
| Isolation and token checks | Runs eleven checks and shows expected and actual results |

The queue and the dead letters live in memory and are shared by visitors, so your run may show their events.

## Why it is built this way

- **The company comes from the verified token.** The order, ledger and dead letter routes read it from there. A company id in the request body or an extra header changes nothing. Anyone using the demo page can still ask for any company's token.
- **A foreign order looks missing.** The lookup filters on company and id, so it answers 404 as for an unused id. Order ids come from one shared counter, so gaps still hint at other traffic.
- **The token checks are explicit.** Only HS256 is accepted, and signature, issuer, audience, expiry and the shape of the company name are checked. There is no key rotation or token revocation.
- **A repeated event does not double post.** Ledger lines are unique per company, order and account. The order and its event are not saved in one transaction, so a crash between them would lose the event.

![The isolation checks with expected and actual results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-scoped-event-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[Web page] --> Server[Node server]
  Server --> Auth[Token check]
  Auth --> Service[Order service]
  Service --> DB[PostgreSQL in process]
  Service --> Queue[Queue]
  Queue --> Worker[Worker]
  Worker --> DB
  Queue --> DLQ[Dead letter list]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript, run by Node 22 without a build step |
| Server | The Node `http` module |
| Database | PostgreSQL through PGlite, inside the server process |
| Tokens | HS256 with `node:crypto` |
| Queue | An in-memory model with a logical clock |
| Tests | The Node test runner |

## Run it

Needs Node 22.18 or newer.

```bash
npm ci
npm run typecheck
npm test
npm start
```

Open http://localhost:8080. Set `PORT` to change the port.

## Technical details

- **Isolation.** The order and ledger queries behind the signed routes in `src/service.ts` filter on the company. The database has no row level security, so a query that forgot the filter would leak.
- **Queue.** A message is hidden for 30 seconds after a receive and, after three failed receives, moves to the dead letter list on a later worker run. **Wait 31 seconds** moves the logical clock, not real time.
- **Tax rule.** The old SQL Server procedure is kept as text and is not run. The check compares the PostgreSQL function with the TypeScript copy over 77 amount and rate pairs.
- **Key reuse.** A repeat with the same company and key, an order number and a valid amount returns the first order, even if the amount differs.
- **Tests.** They cover token rejection, the isolation checks, replay, read-only scope, dead letters, the parity check and bad input.
- **State.** Orders and the queue reset when the server restarts, and so does the signing key unless `JWT_SECRET` is set. A token lasts 15 minutes.
- **Not included.** Real sign-in, a real cloud queue, payments and real company data.
