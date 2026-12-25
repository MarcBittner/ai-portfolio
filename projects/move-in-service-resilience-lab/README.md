# Move-in service resilience lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://move-in-service-resilience-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A person moving into a rented home needs power, internet, renters insurance, air filters and
pest control from five different companies. If one of them is down, the others should still be
set up, and nobody should be charged twice. This lab sends many move-ins at once to pretend
partners, lets you break them, and shows which protections hold.

**Live demo: [move-in-service-resilience-lab.demo.tanglement.ai](https://move-in-service-resilience-lab.demo.tanglement.ai)**

All partners, move-ins and charges are invented.

![The lab after a run, with four design decisions checked against the numbers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/move-in-service-resilience-lab/docs/main.webp)

## Try it

1. Press **1. Normal day: 200 move-ins**. The Result boxes show how many move-ins were set up, and a table marks four design decisions as met or not met. The time target depends on the speed of the host, so a first run can miss it.
2. Press **2. Insurance partner down**. The other four tasks finish, the insurance tasks are set aside, and the Partners table shows the insurance breaker as open.
3. Press **3. Same outage, circuit breaker off**. Each move-in now waits through three timeouts, and the second decision reads "Not met".
4. Press **4. Lost replies, idempotency off**. The power partner charges, its reply comes too late, and the retry charges again. The first decision reports duplicate charges.
5. Tick **idempotency keys** and press **Run with these settings**. Duplicate charges read 0.

## What it does

| Part | What it does |
|---|---|
| Four scenario buttons | Fill in the settings for one story and run it |
| Settings | Number of move-ins, which partner is down, and three switches |
| Result | Counts, time percentiles, duplicate charges and a time chart |
| Decisions table | Requirement, target, measured value and result for four decisions |
| Partners table | Calls, recorded failures and breaker state for each partner |

## Why it is built this way

- **With keys on, a retry reuses the same key.** The key is the move-in id plus the task, and the pretend partner returns its first result for a repeated key. Limit: the partner remembers keys for one run.
- **With the breaker on, a failing partner is skipped for a while.** After 15 straight failures its breaker opens. Once 250 ms pass with no new failure, one call goes through as a test. Limit: a call that succeeds in time closes it and resets the count, even one sent before it opened.
- **Each task of a move-in runs on its own.** A task that fails three times is marked as deferred and the other tasks carry on. Limit: nothing retries a deferred task later.
- **Each partner has a call limit of 40.** Calls over it queue for a free place. Limit: a call that times out frees its place while the partner may still be working on it.

![The same outage with the breaker off, with the time target missed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/move-in-service-resilience-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] -->|settings| S[Node HTTP server]
  S --> R[Run of many move-ins]
  R --> O[Five tasks per move-in]
  O --> G[Call limit, breaker, timeout, retry]
  G --> M[Pretend partners]
  R --> D[Check four decisions]
  D --> P
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript, run by Node without a build step |
| Server | Node's own HTTP module |
| Page | One page with its script, sent by the server |
| Runtime libraries | None |
| Tests | node --test, and tsc for types |

## Run it

Needs Node 22, version 22.18 or later.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/move-in-service-resilience-lab
npm install
npm test
npm start      # http://localhost:8080
```

## Technical details

**The pretend partners.** A normal call takes a fixed delay plus seeded random jitter. A down partner hangs for 400 ms and then fails. The caller gives up after 120 ms. With lost replies on and power not down, the power partner answers late after its first charge for every fourth move-in.

**Retries.** Up to three attempts, with waits of 10 ms and 20 ms between them.

**Some targets.** Zero duplicate charges. At least 99% of the tasks for working partners done. No more than 40 calls waited on per partner.

**Limits.** A burst is capped at 400 move-ins. One run happens at a time for each server process, and a second request is turned away while it runs. There is no sign-in.

**Data.** A run is held in memory and returned to the page. There is no database.

**Tests.** They cover the breaker, the call limit, the timeout, the percentiles, the lost reply with and without keys, and the outage with and without the breaker.

**Not included.** Real partners, a queue for deferred tasks and stored history. No model is used.
