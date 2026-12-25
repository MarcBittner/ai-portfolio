# Subscribe once, charge once

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://reader-subscription-checkout.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-22-339933?logo=nodedotjs&logoColor=white)
![PGlite](https://img.shields.io/badge/PGlite-database-4169E1)

A reader presses Subscribe and pays $8 a month. If a reply gets lost or the button is pressed
twice, a careless system charges the card twice. This demo shows that, the guard
against it, and three designs under load.

**Live demo: [reader-subscription-checkout.demo.tanglement.ai](https://reader-subscription-checkout.demo.tanglement.ai)**

All data is invented and no money moves.

![A payment timeout with protections on: one subscriber and one charge](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reader-subscription-checkout/docs/main.webp)

## Try it

1. The page opens on **Payment times out**. It reads "One subscriber, one charge, one conversion", and the trace shows the second try getting the first charge back.
2. Untick **Protections on (idempotency keys and an outbox)**. The same timeout now gives 2 charges of $8.00.
3. Under **Latency under load**, **Promo spike** is selected. Everything in the request fails 60% of signups. Outbox and queue fails none and replies in 53 ms at p95.
4. Press **Show a bad draft being rejected**. A planted draft appears with the reasons.
5. Press **Ask the model to write it**. You get a short summary from a model or from code, and the source is named.

## What it does

| Part | What it does |
|---|---|
| Break the subscribe flow | Runs one of seven cases, such as a double click or a crashed worker, and prints a trace |
| Latency under load | A simulation of three designs on a normal day, in a promo spike and with a slow processor |
| The proposal | A written plan: problem, targets, options, rollout steps and what to watch |
| The short version for Product | A summary for a product manager, from a model or from code |
| Every failure, protections on and off | The cases side by side |

## How the AI is kept honest

- **Code picks the design, not the model.** It takes the design with the fewest moving parts that meets the targets in all three cases.  Limit: the test for a contrary pick matches a few phrasings, so a draft that argues for another design in other words can pass.
- **Code writes the summary when the model cannot.** This covers no configured model, an error, an offline reply, no answer within 90 seconds by default and a draft that fails the check.
- **A retried charge reuses its key.** With protections on, billing sends the same key for a subscription's first charge, so no new money moves. Limit: the processor here is a database table, and a real one must honour the key.
- **The signup event is saved with the subscriber.** With protections on, one transaction writes both (an outbox), so a crash right after saving does not leave a subscriber unbilled. Limit: the publisher can send an event twice, which the billing key then has to absorb.

![The same timeout with protections off: two charges](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reader-subscription-checkout/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> S[Node server]
  S --> F[Subscribe flow]
  F --> D[(PGlite: subscribers, outbox, queue)]
  F --> X[Simulated processor table]
  S --> Q[Seeded load simulation]
  Q --> R[Proposal and facts]
  R --> M[Model endpoint, optional]
  M --> C[Draft check] --> S
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node 22, no web framework |
| Page | One HTML file with an inline script |
| Data | PGlite, an embedded database held in memory |
| AI | A call, when configured, to a `/v1/chat/completions` endpoint that needs no key and no model name |
| Tests | The Node test runner |

## Run it

Tested with Node 22.

```bash
cd projects/reader-subscription-checkout
npm ci
npm run typecheck && npm test
export LLM_GATEWAY_URL=...   # optional
npm start                    # http://localhost:8080
```

Without a model, leave out the `export` line.

## Technical details

| File | What it does |
|---|---|
| `src/flow.ts` | Schema, signup, outbox publisher, queue, billing and conversion counting, planted failures |
| `src/sim.ts` | Seeded queueing simulation: p50, p95, p99, Apdex, error rate, time to active, peak backlog |
| `src/rfc.ts` | The proposal, with figures filled in from the simulation |
| `src/summary.ts` | Model call, draft check and code summary |

- **Simulated load:** the latency figures come from a model with 32 web slots, 40 queue workers and a 5 second client timeout. They are not measurements of real services.
- **Queue:** a database table. An unacknowledged message comes back after 30 seconds on a simulated clock, and after three tries it is a dead letter.
- **Privacy:** the page asks visitors for nothing. The model receives a fixed instruction and facts written by code.
- **Shared state:** scenarios run one at a time against one in-memory database, which is emptied before each run.
- **Reuse:** an accepted or rejected model reply is reused for up to ten minutes.
- **Not included:** a real payment processor, email, a tracking pixel, a queue service or a workflow engine.
