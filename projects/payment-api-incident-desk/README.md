# Payment API incident desk: find why borrowers were charged twice

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payment-api-incident-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)

A lender's server starts timing out. Borrowers are charged twice, and requests to other
banks fail too. This app lets an engineer read the request logs, choose fixes and replay
the same requests to see what changes.

**Live demo: [payment-api-incident-desk.demo.tanglement.ai](https://payment-api-incident-desk.demo.tanglement.ai)**

All banks, accounts and figures are invented.

![Incident screen with payments debited twice and the log patterns](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-api-incident-desk/docs/main.webp)

## Try it

1. Open the page. It replays 30,000 requests with no fixes. Read **Payments debited twice** (197) and **Failed requests (5xx)**.
2. In the log patterns, click **debited_more_than_once**. The trace shows one payment timing out three times while the bank takes the money twice.
3. In the **Banks** table, click **Bluefin Card Bank**. It never times out, yet its requests show no_free_connection.
4. Under **Action items**, tick the three boxes and press **Replay with these fixes**. Double debits drop to 0 and each tile shows what it was before.
5. Press **Write incident notes** for a text summary with the evidence for each action.

## What it does

- **Banks:** requests, failure rate, 95th percentile latency and double debits for each of five banks.
- **Log patterns:** up to seven of the most frequent problems for the chosen bank.
- **Request trace:** each step of one sample request, with its timing.
- **Action items:** three fixes you can switch on, then replay.

## Why it is built this way

- **The replay uses the API's request handler.** The retry, cache, breaker and pool code is the same. The HTTP API runs it with all three fixes on, against a second simulated bank with no outage.
- **Both replays get the same list of requests.** It comes from a fixed seed. The bank's random replies are drawn in call order, so they shift when a fix changes which calls are made.
- **One slow bank can use up the shared connections.** All five banks draw on one pool of 64. A request that would wait over 3 seconds gets 503.
- **A breaker holds payments to a failing bank.** It opens when half of a bank's last 20 calls fail, with a 10 second cooldown. The replay handles one request at a time, so there the pause can look longer and a retry can slip through. A held payment gets 202 and nothing sends it later. One that already timed out once can get this answer too, though the bank may have taken the money.

![The same screen after replaying with the three fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-api-incident-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|POST /api/replay| E[Express]
  C[API client] -->|/v1 routes| E
  E --> H[Request handler]
  H --> P[Cache, breaker, connection pool]
  H --> S[Simulated banks]
  E --> A[Log analysis]
```

## Stack

| Layer | Choice |
|---|---|
| Web | React 18, bundled with esbuild, chart in plain SVG |
| API | TypeScript on Node with Express |
| Data | In memory |
| Tests | The Node test runner |

## Run it

Needs Node 22.18 or newer.

```bash
npm ci
npm run typecheck
npm run build:web
npm test
npm start   # http://localhost:8080
```

The balance route then answers for a made-up account such as acc_bluefin_1.

## Technical details

- **Routes:** `GET /v1/accounts/{id}/liabilities` and `POST /v1/payments`, which needs an `Idempotency-Key` header. A repeat of a key with a valid body gets the first result, even for another account or amount. The last 50,000 keys are kept.
- **Logs:** each request on these two routes that passes the input checks writes one JSON line.
- **Speed figure:** the requests per second on screen time the handler alone, without network or disk.
- **Tests** cover double debits and their fix, the breaker protecting healthy banks, and the API's key and repeat behaviour.
- **Not included:** sign-in, a database, real bank connections or real payment rails.
