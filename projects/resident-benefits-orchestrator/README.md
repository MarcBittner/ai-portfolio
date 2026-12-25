# Resident benefits move-in orchestrator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://resident-benefits-orchestrator.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

When a resident moves in, internet, renters insurance, air filter delivery and pest control may
need switching on by outside providers. A provider can be slow, down, or succeed while its reply
gets lost. This demo runs the same move-ins and faults through two designs and checks which one holds.

**Live demo: [resident-benefits-orchestrator.demo.tanglement.ai](https://resident-benefits-orchestrator.demo.tanglement.ai)**

The providers, move-ins and figures are invented.

![The requirement checks for a run with an internet provider outage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/resident-benefits-orchestrator/docs/main.webp)

## Try it

1. Leave **Design** on **Sync chain: call providers inside the request** and **Provider outage (45 s)** on **internet**, then press **Run move-ins**. Five requirements fail, among them services activated twice and move-ins left half done.
2. Change **Design** to **Outbox: accept, then workers activate** and press **Run move-ins** again. With these settings all six requirements pass.
3. Press **Measure scaling**. A table shows 8 to 256 workers. Time to ready falls as workers are added and flattens near the top.
4. Read **4. Trace of the hardest move-in**: each provider call, its attempt number and its reply.
5. Press **Architecture decisions and diagram** to read the choices as plain text.

## What it does

| Part | What it does |
|---|---|
| Design and failure | Choose the design, one provider to take down or none, the number of move-ins and the number of workers |
| Requirements checked | Six pass or fail checks on the run, with the observed value and a summary of counts and monthly billing |
| Scaling table | The same load at six worker counts: reply time, ready time and move-ins ready per second |
| Trace | The calls for the move-in that needed the most of them |

## Why it is built this way

- **In the outbox design the reply does not wait for a provider.** The move-in and one pending entry per service are recorded together and workers make the calls. The limit: the entries live in memory, and the 12 ms reply time is a fixed figure in the model, not a measurement.
- **The outbox design retries with the same provider key.** The simulated provider counts a repeated key once, so a lost reply does not activate the service again. A real provider would have to honor the key the same way.
- **The outbox design pauses a failing provider.** A failed call is retried after a backoff that doubles, and five failures in a row for one service set a 15 second pause on it. A sixth failed attempt marks the service for a person.
- **The same settings give the same results.** Provider delays and faults come from a seed and time is virtual. Only the engine time on screen changes from run to run.

![The scaling table and the trace of one move-in](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/resident-benefits-orchestrator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  S --> R[Scenario runner and checks]
  R --> D[Sync chain or outbox design]
  D --> E[Enrollment rules]
  D --> C[Virtual clock]
  D --> P[Simulated providers]
```

## Stack

| Part | Choice |
|---|---|
| Language | `.mts` sources compiled by `tsc` in strict mode |
| Server | Node 22 built-in HTTP server, no runtime packages |
| Page | One HTML file with an inline script |
| Tests | Node.js test runner |
| Container | Dockerfile on node:22-slim with a separate build stage |

## Run it

Needs Node 22 or newer.

```sh
npm ci
npm test
npm run build && npm start   # http://localhost:8080
```

## Technical details

- **Layout:** `src/domain` holds the enrollment rules, `src/app` the two designs and their checks, `src/adapters` the virtual clock and simulated providers. The designs reach providers and time through two interfaces, `ProviderPort` and `Clock`.
- **Simulation:** a move-in arrives every 20 ms. The chosen provider is down from second 5 to second 50. Calls fail 2% of the time and lose the reply 2% of the time. Runs from the page deliver one move-in in twenty twice.
- **Billing:** a resident is billed for services the run marked active.
- **Endpoints:** `GET /`, `/health` and `/decisions`; `POST /api/run` and `/api/scaling`. Move-ins are held between 1 and 5000 and workers between 1 and 512. A body over 4096 characters or text that does not parse as JSON gets status 400. An empty body runs the default settings.
- **Data:** results are not stored. Each request builds its run in memory.
- **Tests:** they cover both designs under faults, a service handed to a person, a late failure on an active service, more workers, a repeated run and out-of-range input.
- **Not included:** a real database, queue or provider, and sign-in. More in [docs/decisions.md](docs/decisions.md).
