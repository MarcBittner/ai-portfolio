# Member box platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://member-box-platform-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![Kong](https://img.shields.io/badge/Kong-gateway-003459?logo=kong&logoColor=white)](https://konghq.com/)

A beauty box subscription has several product teams. They need the same buttons, the same
rules at the front door and one fair way to tell whether a new feature helps. This demo is
that shared layer.

**Live demo: [member-box-platform-demo.tanglement.dev](https://member-box-platform-demo.tanglement.dev)**

All members, prices and teams are invented. The first load can take a minute.

![Three shared storefront cards and an experiment result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-box-platform/docs/main.webp)

## Try it

1. Under **One component library**, set **Accent color** to Blush and press **Check and release**. The release is blocked because white text on it is hard to read. Choose Plum and press it again: all three cards move to kit v2.
2. Press **Send 400 members through the gateway**. Group B adds more products but is much slower, so the answer is **Hold B**.
3. Switch on **Cache the product picks** and send again. The speed gap closes and the answer is **Ship B**.
4. Press **Press skip 8 times as one member**. Five requests are accepted and three are refused with 429, unless the presses run into a new clock minute.
5. Press **Send through gateway** under **Guard rail for AI features**. The sample's email, card number and phone number are replaced before the app sees them.

## What it does

| Part | What it does |
|---|---|
| Component library | One card component for three storefronts, with a contrast check on release |
| Experiment | Sends 400 invented members through the gateway and says ship, hold or keep running |
| Skip limit | Allows 5 skip requests per clock minute for each member id |
| Prompt guard | Replaces personal details in a prompt and refuses one over 600 bytes |

## Why it is built this way

- **One release check covers three storefronts.** The accent color must reach 4.5 to 1 against white text. Limit: the check runs in the page and covers the accent color only.
- **The gateway assigns the experiment group.** It hashes the member id and overwrites a group header sent by the caller. Limit: the caller still sends the id, so choosing an id chooses a group.
- **A lift does not ship if it slows the page too much.** With at least 100 members in each group, B is held when it adds more than 100 ms at p95 over group A, or when its error rate is over one point higher. It ships only if the gain is also clear of chance.
- **Limits and cleaning sit in the gateway.** Limit: the skip limit counts by a header the caller chooses, and the cleaner catches only some formats. A phone number written as (415) 555-0142 passes.

The product pick service is a timed delay, and which members add a product is fixed sample data. With no other callers, the lift repeats between runs.

![The experiment with the cache on and the gateway prompt guard](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-box-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> K[Kong gateway]
  K --> E[member-experiment]
  K --> L[rate-limiting]
  K --> G[prompt-guard]
  K --> N[Next.js app]
  K --> S[route-stats counts]
  N --> K
```

## Stack

| Part | Choice |
|---|---|
| Page and API | Next.js 15, React, TypeScript |
| Components | Chakra UI |
| Gateway | Kong, no database, three custom Lua plugins |
| Tests | Vitest |

## Run it

The whole app, with the gateway, needs Docker.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/member-box-platform
docker build -t member-box-platform .
docker run -p 127.0.0.1:8080:8080 member-box-platform
```

The tests need only Node 22: `npm ci && npm test`.

## Technical details

**Privacy.** The prompt route only sends the cleaned text back. No model is called. The guard cleans the prompt field, not other fields.

**Limits.** A visitor who presses while a run is going is asked to try again. Experiment counts live in gateway memory and are cleared at the start of each run. The reset address only answers calls from inside the container.

**Tests.** They cover the release check, the ship or hold rule, the group split and the cleaner. The last two load the Lua plugin files.

**Not included.** Sign-in, a database and outside monitoring.
