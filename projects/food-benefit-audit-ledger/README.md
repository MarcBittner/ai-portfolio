# Meal benefit audit ledger

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://food-benefit-audit-ledger-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A health plan can pay for prepared meals as part of a member's care. A dietitian asks
for them, a meal vendor delivers, and an auditor later asks what was approved and what
arrived. This app keeps that record through retried requests, repeated messages and a
crashed worker.

**Live demo: [food-benefit-audit-ledger-demo.tanglement.ai](https://food-benefit-audit-ledger-demo.tanglement.ai)**

The member, vendors and requests are invented.

![The guided path on the left and the ledger of recorded events on the right](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/food-benefit-audit-ledger/docs/main.webp)

## Try it

1. Press **Reset demo**, then **Request 21 meals**, then **Send the same request again**. The second reply says "Replayed" and no second authorization appears.
2. Press **Process one message** to hand the order to the vendor.
3. Press **Vendor: 7 meals delivered**, then **Vendor retries same shipment**, then **Process queue**. The retry is dropped and one delivery of 7 meals is recorded.
4. Press **Process, then crash before ack**, then **Advance 31 s**, then **Process again**. The message comes back, is seen as already applied, and adds no ledger entry.
5. Press **Edit event #2**. The chain status reads "chain BROKEN at event 2". Press **Open audit packet** to see the authorization, its events and that status.

## What it does

| Part | What it does |
|---|---|
| Guided path | Six numbered steps that walk one authorization from request to audit |
| Ledger | Each recorded step with its actor, data and the start of its hash, plus the chain status |
| Reconciliation | Approved and delivered meals per authorization whose status is not denied, with a finding, and the queue counts |
| Audit packet | One authorization with its events, chain status and a privacy note, as JSON |
| Reset demo | Clears the state that visitors share |

The approval rule caps the three plans at 84, 56 and 28 meals. A request above the cap is trimmed to it, and one above twice the cap is denied.

## Why it is built this way

- **A repeated request returns the first authorization.** The create call needs an `Idempotency-Key` header. Sending the same request again with that key returns that authorization in its current state. A different member, plan, condition text or meal count is refused. The limit: keys are held in memory, so a reset or restart forgets them.
- **A repeat of an applied delivery is not added again.** The queue drops a shipment id that is still waiting, and the worker remembers the ids it has applied. The limit: only the shipment id is compared, so reusing an id can drop a real delivery.
- **A message that keeps failing is set aside.** An unacknowledged message returns after 30 seconds of demo-clock time. Once it has been received three times, a later pass that reaches it moves it to a dead-letter list. The limit: the queue is a small in-memory model of this behaviour, not a queue service.
- **Editing an earlier event shows in the chain check.** Each event is hashed with SHA-256 together with the hash of the one before it. The limit: someone who recomputes that event's hash and the later ones, or removes events from the end, passes the check.
- **The member's name field reaches the ledger as a token.** The limit: the name stays in server memory beside the idempotency key, the token can be guessed from a name, and the condition is stored in plain text.

![The chain check naming the edited event, with the audit packet open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/food-benefit-audit-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON| S[Node HTTP server]
  S --> A[Authorization service]
  A --> L[(Hash-chained ledger, in memory)]
  A --> Q[(Queue, in memory)]
  V[Vendor delivery call] --> S
  Q --> W[Worker step] --> L
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, run without a build step |
| Screen | One page with a plain script, in `src/ui.ts` |
| Data | In memory |
| Tests | `node --test` |

## Run it

Use Node 22, at least version 22.18.

```bash
cd projects/food-benefit-audit-ledger
npm install
npm test
npm run typecheck
npm start
```

Then open http://localhost:8080.

## Technical details

- **Main calls:** `POST /api/authorizations`, `POST /api/queue/process`, `POST /api/vendor/deliveries`, `GET /api/authorizations/:id/audit-packet`, `GET /api/state` and `GET /health`.
- **Demo clock:** it stands still except when you advance it, which is what brings a crashed message back.
- **Data:** state is shared by visitors. The guided path works on `AUTH-0001`, so reset before you start.
- **Limits:** there is no sign-in, anyone can reset or edit the ledger, and vendor calls are not checked for a sensible meal count.
- **Tests:** they include idempotent create, trimming and denial, duplicate delivery, crash before acknowledge, the dead-letter list, reconciliation and tamper detection.
- **Not included:** a database, a real queue service, or real member data.
