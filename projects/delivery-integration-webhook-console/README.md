# Delivery API and webhook integration console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://delivery-integration-webhook-console-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

When a shop connects its orders to a delivery service, the trouble starts with repeated requests,
lost messages and fake ones. This console lets both sides try those cases by hand before launch,
and keeps a checklist of what has to be signed off first.

**Live demo: [delivery-integration-webhook-console-demo.tanglement.ai](https://delivery-integration-webhook-console-demo.tanglement.ai)**

The shops, orders, addresses and API keys are invented.

![A delivery's signed webhook message and what the customer side received](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-integration-webhook-console/docs/main.webp)

## Try it

1. Press **Create endpoint**, then **Create delivery**. A delivery is made, and a message with a signature that proves its sender reaches the customer side.
2. Press **Send the same request again**: the first delivery comes back and no second one is made. Press **Same key, different body**: it is refused.
3. Press **Verify a tampered body**: the signature does not match. Press **Advance 10m**, then **Verify genuine signature**: the message is now too old.
4. Press **Take customer endpoint down (503)**, change **Idempotency-Key** to a new value and press **Create delivery**. Press **Advance 30s**, then **Advance 2m**. After three failed attempts the event is set aside.
5. Press **Bring customer endpoint up (200)**, then **Replay from dead-letter**: it is accepted. Press **Resend (dedupe check)**: the customer side spots the duplicate.

## What it does

| Part | What it does |
|---|---|
| Subscribe webhook endpoint | Registers where events go and which kinds are wanted |
| Create a delivery | Sends an order with a key that marks repeats |
| Verify the signature | Checks a genuine message, a changed one and an old one |
| Dead-letter queue | Shows failed attempts, their next try, and the events set aside |
| Move a delivery through its statuses | Steps from requested to delivered, and refuses a skipped step |
| Go-live readiness board | Ten items to sign off before launch |
| API reference | The routes, also served at `/openapi.json` |

## Why it is built this way

- **A repeated request makes one delivery.** The server keeps a key for each request and a hash of its body, so a repeat gets the first answer back and a changed body is refused. A sender that makes a new key for a retry still creates a second delivery.
- **A changed or old message fails the check.** The signature covers the body and the time, and is good for 300 seconds. A genuine message sent twice inside that window passes twice, so the receiver also has to remember event ids.
- **A failed event is kept, not dropped.** It is tried three times, with waits of 30 and 120 seconds, then set aside for a person to send again. Events live in memory, so a restart loses them.
- **A customer's key reads only that customer's deliveries.** A key also carries a list of what it may do, and a read-only key cannot create. The screen itself is not covered: the demo routes under `/api/` have no sign-in and show the data and keys of all sample customers.

![An event set aside after three failed attempts, with the button to replay it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-integration-webhook-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Shop system or console page] -->|key and order| A[Delivery API]
  A --> D[Deliveries and request keys]
  A --> E[Signed events]
  E -->|try, wait, try again| R[Simulated customer endpoint]
  E -->|three failures| Q[Dead-letter queue]
  Q -->|replay| R
```

## Stack

| Layer | Choice |
|---|---|
| API | TypeScript on the Node 22 `http` module, no runtime packages |
| Screen | React 18, bundled with `esbuild` |
| Signing | HMAC from `node:crypto` |
| Tests | `node --test` |

## Run it

Needs Node 22. No database and no key. The page opens on port 8080.

```bash
npm ci
npm test
npm run build
npm start
```

## Technical details

- **Privacy:** the only data is what visitors type into the demo. It is held in memory, shared by visitors and gone after a restart.
- **Simulated parts:** no message leaves the server. The customer endpoint is a stand-in inside the app, and time moves when a button is pressed.
- **Secrets:** reading the endpoint list shows a shortened secret, but changing an endpoint returns the full one. A real service should not do that.
- **Limits:** a repeat returns the delivery as it was first stored, even if its status has moved on. One person can sign the whole go-live board.
- **Tests:** 10 tests cover keys, repeats, signatures, retries, replay, statuses and the board.
- **Not included:** real HTTP calls to a customer, a database, key rotation, and rate limits.
