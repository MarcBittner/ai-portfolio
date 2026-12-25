# Vendor Integration Hub

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vendor-integration-hub-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Before accepting a customer, a company often asks outside services: is the business registered,
is the ID real, is the name on a sanctions list? Each answers in its own format and fails in its own way.
This app puts one API in front of five of them and keeps working when one breaks.

**Live demo: [vendor-integration-hub-demo.tanglement.ai](https://vendor-integration-hub-demo.tanglement.ai)**

All vendors, businesses and people are invented.

![A completed check with five vendor answers, next to the vendor panel with its circuit breakers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vendor-integration-hub/docs/main.webp)

## Try it

1. Visitors share the vendor settings, so first set each of the five vendors to **ok** and wait three seconds. Keep **Acme Freight LLC** and press **Run check**. Five vendors answer, each with a decision and a score, and the check ends as **completed**.
2. In **Vendors and circuit breakers**, set **sanctions-screen** to **down** and run the check again. Four vendors finish. The event log shows the retries, then a row appears under **Dead letters**. The check says **needs_attention**.
3. Set **sanctions-screen** back to **ok**. If its breaker shows open, wait three seconds. Press **Replay**. The same check becomes **completed**.
4. Pick **Poison Pill Ltd** and press **Run check**. New rows appear under **Dead letters**.
5. Press **Fire 60-check burst**. With an empty queue, 20 checks are accepted and 40 are refused. Then press **Hit free key 8x**: after a burst of five, calls start to answer 429, too many requests. One call comes back each second, so a slow connection lets a later one through.

## What it does

| Part | What it does |
|---|---|
| Run a check | Sends one subject to the vendors and shows each decision and score, with evidence in v2 |
| Vendors and circuit breakers | Sets a vendor to ok, flaky or down, and shows its breaker |
| Backpressure and rate limits | Shows the bus lag and what happens when too much work arrives |
| Dead letters | Lists jobs that gave up |
| Recent checks | The latest eight checks with their status |
| Event log | Shows attempts, retries, dead letters and rejections |

## Why it is built this way

- **One contract hides five formats.** Each vendor has an adapter that turns its answer into the same shape, and the hub refuses an answer with an unknown decision or a score outside 0 to 100. A wrong score inside that range passes.
- **A broken vendor's jobs wait outside the queue.** A job with a temporary failure is tried again later, up to four attempts, then stays under Dead letters until a person replays it. The limit: waiting retries count toward 40.
- **A failing vendor gets a pause.** Five temporary failures without a success between them open the breaker. Skipped calls still use up a job's attempts, so a job can give up without reaching the vendor.

![One vendor is down: four results, one dead letter with its Replay button, and the retries in the event log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vendor-integration-hub/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Page or SDK] --> A[REST API: keys, limits, v1 and v2]
  A --> B[Job queue in three partitions]
  B --> K[Circuit breaker per vendor]
  K --> V[Five adapters and simulated vendors]
  V --> S[(Checks in memory)]
  B -->|gave up| D[Dead letters]
  D -->|replay| B
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript run directly by Node 22, no runtime packages |
| Screen | One page with plain browser code |
| Data | In memory |
| Tests | The Node test runner |

## Run it

The project asks for Node 22.18 or newer. There is no build step.

```bash
npm ci
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Versions:** `/api/v2/checks` adds a risk band and evidence. `/api/v1/checks` keeps the older shape, and its successful answers carry a deprecation header.
- **Keys:** `demo-key-free` allows 5 calls, then 1 per second. `demo-key-pro` allows 30, then 10 per second. They are public demo keys, not real sign-in.
- **Client:** `sdk/client.ts` waits and tries again after a 429 or 503, up to four times.
- **Privacy:** `/api/v2/state` needs no key and shows names in recent checks, so do not type real ones.
- **Limits:** a replay is accepted even when the queue is full. Accepted work lives in memory, so a restart loses it.
- **Tests:** in `test/`, run by `npm test`.
- **Not included:** real vendors, a database, a message broker, user accounts and alerts.
