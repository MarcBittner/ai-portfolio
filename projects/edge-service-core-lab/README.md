# One shared front door for API services

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://edge-service-core-lab-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Every API service has to check who is calling and how much they may call, and should not
ask its backend twice for the same answer. This app runs those layers as one chain and
shows what each layer decided on a single call.

**Live demo: [edge-service-core-lab-demo.tanglement.ai](https://edge-service-core-lab-demo.tanglement.ai)**

The tenants and keys are invented, and the coordinates are made up. No language model is used.

![One call, with each layer's decision and time](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edge-service-core-lab/docs/main.webp)

## Try it

1. Press **Pro key: look up "flatiron"**. Four layers each report a decision and a time.
2. Press **Free key: try to export**. The policy denies it with a 403.
3. Press **Burst 30 calls, free key**. On a quiet server, 5 calls pass and 25 get a 429.
4. Press the flatiron button again, then **Take backend down**. **Pro key: new place** returns a 503, while **Pro key: "flatiron" again** still answers from the cache for about half a minute. Press **Bring it back**.
5. Press **Run conformance suite**. It reports 11 of 11 checks passed.

## What it does

The page has five panels.

- **Call the API and watch every layer decide:** authenticate, authorize, rate limit, then cache and handler.
- **Rate limit across a fleet of servers:** three limiters count in one shared store.
- **Cache that survives a stampede and a dead backend:** one load per key at a time, and old answers while reloading.
- **Conformance suite: the shared test any service runs:** checks of the chain, run on new instances of it.
- **99.99% monthly uptime: the error budget:** what your incidents leave of it.

## Why it is built this way

- **A deny beats an allow, and no match is a deny.** The free and pro plans each have a short policy. Limit: the match is case-sensitive, so `Restricted-site` is allowed.
- **The limiters count in one shared store.** In a replay of 300 calls, per-server counters let all 300 through a limit of 100, and the shared counter lets 100. Limit: the servers are objects in one process, standing in for a shared store.
- **Concurrent misses for one tenant and place become one backend call.** The cache keeps one load per key in flight. Limit: an answer lasts at most 35 seconds, and a full cache of 500 drops it sooner.
- **The error budget is arithmetic.** 99.99% over 30 days is 259.2 seconds. Limit: the incidents and error ratios are typed in, not measured.

![The conformance suite results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edge-service-core-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page or API client] --> S[Node server]
  S --> A[Authenticate] --> Z[Authorize] --> R[Rate limit] --> C[Cache and handler]
  R --> K[(Shared counter)]
  C --> U[Simulated geocoder]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node.js, using `node:http` |
| Page | One page written by the server |
| Data | In memory |
| Tests | The `node:test` runner |

## Run it

Use Node 22, version 22.18 or later. From the repository root:

```bash
cd projects/edge-service-core-lab
npm install
npm test
npm run typecheck
npm start
```

Then open http://localhost:8080.

## Technical details

- **Keys:** two demo keys, shown on the page. The server looks them up by their SHA-256 hash.
- **Rate limit:** it counts by clock second and weighs in the previous one, so it only approximates a sliding window. The free plan is set to 5 and the pro plan to 50.
- **Burn rate:** the page rule fires when both the 1 hour and 5 minute ratios burn at 14.4 times the budget, after rounding to one decimal.
- **Tokens:** signing and checking of expiring tokens is in `src/auth.ts` and tested, but no route uses it.
- **Backend:** a hash with a short delay, not a real geocoder.
- **Access:** there is no sign-in on the demo controls, and visitors share counters, cache and backend state.
- **Tests:** 8 tests.
- **Not included:** a real shared store, stored data or more than one process.
