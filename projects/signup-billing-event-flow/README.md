# Join once, charge once

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://signup-billing-event-flow.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![PGlite](https://img.shields.io/badge/PGlite-4169E1?logo=postgresql&logoColor=white)](https://pglite.dev/)

A person joins a paid membership, the network hiccups, and they are charged twice or not at
all. This app breaks a signup on purpose, compares three ways to build it, and writes up the
change it recommends.

**Live demo: [signup-billing-event-flow.demo.tanglement.ai](https://signup-billing-event-flow.demo.tanglement.ai)**

All data is made up. The payment processor is simulated and no money moves.

![A payment timeout with protections on, ending in one charge](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signup-billing-event-flow/docs/main.webp)

## Try it

1. The page opens on **Payment times out** with **Protections on** ticked. The steps end in one member and one charge.
2. Untick **Protections on**. The same failure now makes two charges of $59.95.
3. With the box still unticked, press **Crash after saving**. The member is saved but never charged.
4. Under **Latency under load**, press **Normal day**, **Promo spike** and **Slow payment processor** and compare the three designs.
5. Press **Show a bad draft being rejected** to see why a summary was refused. **Ask the model to write it** asks for a real one.

## What it does

| Part | What it does |
|---|---|
| Break the signup | Seven scenarios, each run against a small database, with a step-by-step trace |
| Latency under load | A simulation of three designs: response times, errors, Apdex, time to active and backlog |
| The proposal | Problem, targets, options and tradeoffs, a recommendation, migration steps, what to watch, a diagram and when not to stop here |
| The short version for Product | A summary from a model, checked by code, or written by code |
| Every failure, protections on and off | The seven scenarios side by side |

## How the AI is kept honest

- **The recommendation comes from code.** The code takes the designs that meet the targets in all three traffic cases and picks the one with the fewest moving parts. The limit: the figures come from a seeded simulation, not a load test, and the count of parts is set by hand.
- **A model draft is checked before it is shown.** It is replaced by a summary written by code if it does not contain the letters "queue", is under 40 characters, or uses phrases such as "recommend the workflow". The limit: advice against the queue in other wording passes.
- **With protections on, a repeat charges once.** A repeat of the same Join key writes nothing, and billing sends one key per subscription to the processor. The limit: this is one visitor in a simulation. Email is not unique, so a Join with a new key makes a new member.
- **The event is saved with the member.** With protections on, both are written in one transaction, so in the crash scenario the publisher still finds the event and billing runs. The limit: here the publisher is a step in the same program, and a declined card still leaves a pending member.

![The simulation results and the proposal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signup-billing-event-flow/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> F[Signup, outbox, queue, billing]
  F --> D[(PGlite)]
  S --> L[Load simulation]
  L --> P[Proposal and facts]
  P --> M[Model gateway, optional]
  M --> C[Draft check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, run directly, with no web framework |
| Database | PGlite, an embedded SQL database, held in memory |
| Page | One HTML file with its script inline |
| Tests | `node:test` |

## Run it

`package.json` asks for Node 22.18 or later.

```bash
npm ci
npm run typecheck && npm test
npm start   # then open http://localhost:8080
```

Set `LLM_GATEWAY_URL` to use a model. The server posts to `/v1/chat/completions` there with no key and no model name. Without it, code writes the summary and the page says so.

## Technical details

- **Queue:** a database table that acts like a message queue: a message that is not acknowledged comes back after 30 seconds, and one still unacknowledged after three tries counts as dead-letter.
- **Simulation:** 120 seconds of traffic, 32 web slots, 40 queue workers and a 5 second client timeout. A normal day is 15 signups a second, and the spike is 120.
- **Shared state:** one database for all visitors, so scenario runs wait their turn.
- **Model calls:** a model draft, kept or rejected, is reused for about ten minutes.
- **Privacy:** the pages take no personal details. What the browser sends is which scenario, which switch and which summary button.
- **Data:** one invented visitor, one price and a simulated processor.
- **Not included:** no real queue, workflow engine or payment provider, no accounts, and no load test.
