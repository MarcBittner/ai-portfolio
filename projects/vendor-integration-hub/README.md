# Vendor Integration Hub

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vendor-integration-hub-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Before a company accepts a new customer, it often asks several outside services: is the business registered,
is the ID real, is the name on a sanctions list? Each service answers in its own format and fails in its own way.
This app puts one API in front of five of them and keeps working when one breaks.

**Live demo: [vendor-integration-hub-demo.tanglement.ai](https://vendor-integration-hub-demo.tanglement.ai)**

All vendors, businesses and people are invented. No real check is made.

![A completed check with five vendor answers, next to the vendor panel with its circuit breakers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vendor-integration-hub/docs/main.webp)

## Try it

1. Visitors share the vendors, so first set all five to **ok** under **Vendors and circuit breakers** and wait five seconds. Keep **Acme Freight LLC** and press **Run check**. Five vendors answer, each with a decision and a score, and the check ends as **completed**.
2. Set **sanctions-screen** to **down** and run the check again. Four vendors finish. The event log shows the retries, then a row appears under **Dead letters**. The check says **needs_attention**.
3. Set **sanctions-screen** back to **ok** and press **Replay**. The same check becomes **completed**.
4. Pick **Poison Pill Ltd** and press **Run check**. All five vendors refuse its country for good, so there are no retries and no replay button.
5. Press **Fire 60-check burst**. With an empty queue, 20 checks are accepted and 40 are refused. Then press **Hit free key 8x**: calls after the fifth start to answer 429, too many requests. On a slow connection fewer do, or none.

## What it does

| Part | What it does |
|---|---|
| Run a check | Sends one subject to the vendors and shows each decision, score and evidence |
| Vendors and circuit breakers | Sets a vendor to ok, flaky or down, and shows its breaker |
| Backpressure and rate limits | Shows the bus lag and what happens when too much work arrives |
| Dead letters | Lists jobs that gave up, with Replay where a retry can help |
| Event log | Shows attempts, retries, dead letters and rejections |

## Why it is built this way

- **One contract hides five formats.** Each vendor has an adapter that turns its answer into the same shape, and the hub refuses an answer that does not fit. It checks the form only. A wrong score in the right form passes.
- **A broken vendor does not hold up the others.** A failed job waits outside the queue and is tried again later, up to four attempts. If the outage lasts longer, the job stays under Dead letters until a person replays it.
- **A failing vendor gets a pause.** After five retryable failures in a row the breaker opens for three seconds. Skipped calls still use up a job's attempts, so a job can give up without reaching the vendor.
- **Too much work is refused, not hidden.** A check gets 503 and a time to come back if its own jobs would bring the queue above 40. A full check has five jobs, so it is refused from 36 waiting. Accepted work lives in memory, so a restart loses it.
- **A repeated request starts one check.** Send the same `Idempotency-Key` again and you get the first check back. This holds for ten minutes, and the hub does not notice if the second request has a different body.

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

Needs Node 22.18 or newer. There is no build step.

```bash
npm ci
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Versions:** `/api/v2/checks` adds a risk band and evidence. `/api/v1/checks` keeps the older shape and sends a deprecation header. The same check can be read through both.
- **Keys:** `demo-key-free` allows 5 calls, then 1 per second. `demo-key-pro` allows 30, then 10 per second. They are public demo keys, not real sign-in.
- **Client:** `sdk/client.ts` waits and tries again after a 429 or 503. The API is described in short form at `/openapi.json`.
- **Errors:** a bad key gets 401 and a bad body gets 400, both as problem JSON.
- **Privacy:** visitors share one state, and `/api/v2/state` needs no key. It shows the names in recent checks, so do not type real ones into the API.
- **Limits:** a replay is accepted even when the queue is full. Checks are kept until the server restarts.
- **Tests:** they cover the adapters, both versions, keys, rate limits, repeated requests, retries, replay, the breaker, refused work and the client.
- **Not included:** real vendors, a database, a message broker, user accounts and alerts.
