# Shared Rate Limit Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-edge-rate-limit-lab-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

When one service runs on many servers, a customer's request limit has to be shared by all
of them, or it multiplies. This app shows a shared limit, a key check, a cache under load
and what each choice costs when the shared store fails.

**Live demo: [shared-edge-rate-limit-lab-demo.tanglement.ai](https://shared-edge-rate-limit-lab-demo.tanglement.ai)**

All customers, keys and traffic are invented.

![Per-node limits compared with one shared limit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-edge-rate-limit-lab/docs/main.webp)

## Try it

1. Under the first heading press **Run**. Counting on each node separately allows 36 of 60 requests; one shared limit allows 12.
2. Press **Run all three policies**. Failing closed spends 11.6% of the monthly downtime budget. Change the target to 99.999 and run again: it is over budget.
3. Under the third heading press **Run**. A plain cache calls the origin 200 times, the single-flight cache once.
4. Pick the free key and press **Send 15**: about ten pass and the rest get 429. Tick **needs write scope** and press **Send 1** for a 403. Pick the revoked key or the tampered one for a 401.
5. Set the policy to fail closed, press **Take down**, then **Send 15** with the free key and the box cleared: each gets 503. Press **Bring up**.

## What it does

| Part | What it shows |
|---|---|
| Shared limit | The same traffic against separate per-node limits and one shared limit |
| Store goes down | Fail closed, fail open and local fallback against a 30 second store failure |
| Hot cache entry | Many requests at once for an empty cache entry, with and without a shared fetch |
| Real request | A key and scope check, then the limit, with a trace when the key and scope check passes |

![The three failure policies and their cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-edge-rate-limit-lab/docs/after.webp)

## Why it is built this way

- **One shared bucket holds the plan across nodes.** It refills, checks and takes a token in one call. The limit: the nodes and the store are simulated in one process.
- **Failure behaviour is a setting with a visible cost.** You can compare the three policies side by side. The limit: the comparison uses a virtual clock and invented traffic.
- **Concurrent misses share one fetch.** The first request calls the origin and the others wait for it. The limit: this works inside one process only.

## Architecture

```mermaid
flowchart LR
  P[Web page] --> H[Node HTTP server]
  H --> T[Trace] --> A[Key and scope check] --> L[Limiter]
  L --> S[(Shared store in memory)]
  H --> C[Scripted scenarios]
```

## Stack

| Part | Used |
|---|---|
| Server | Node 22 running TypeScript directly, no runtime dependencies |
| Keys | HMAC signature from Node crypto |
| Page | One HTML file |
| Tests | Node test runner |

## Run it

You need Node 22.18 or a later Node 22.

```sh
cd projects/shared-edge-rate-limit-lab
npm ci
npm run typecheck && npm test
npm start
```

Then open http://localhost:8080.

## Technical details

- **Data:** the store, the policy and the outage switch are in memory and shared by all visitors.
- **Local fallback:** the scripted comparison shows it. For live requests it does not limit, because a new limiter is made for each request.
- **Sizes:** the two POST routes refuse bodies over 10,000 characters.
- **Tests:** the downtime budget, the shared limit with random node counts, the three outage policies, the cache and the key checks.
- **Not included:** a real Redis, more than one process and a load test.
