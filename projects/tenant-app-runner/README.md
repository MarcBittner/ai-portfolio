# Tenant app runner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tenant-app-runner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Hono](https://img.shields.io/badge/Hono-E36002?logo=hono&logoColor=white)](https://hono.dev/)

A company that hosts AI-generated apps runs code nobody has reviewed next to other
customers' apps. This demo runs one bad app beside a normal online shop, with and without
limits, and counts how many of the shop's customers were turned away.

**Live demo: [tenant-app-runner.demo.tanglement.ai](https://tenant-app-runner.demo.tanglement.ai)**

The shop, the apps and all data are invented.

![Order report export after a load test, with the shop's lost requests in red](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-app-runner/docs/main.webp)

## Try it

1. Keep **Order report export** selected and press **Deploy**. The page points at line 1, a list that only grows, and fills in four limits.
2. Press **Run the load test**. For about 10 seconds you see the shop's served and failed requests. Then one sentence says what the shop lost. Without limits, the leak drags down the process both apps share. With limits, only the leaking app is stopped and restarted.
3. Select **Product search**, press **Deploy**, then **Run the load test**. Without limits, one slow text check freezes the shop too, and it loses most of its requests. With limits, the app is stopped each time it reaches its time limit.
4. Type `4096` in **Memory (MB)**, empty **Time per request (ms)**, type `-3` in **Requests at once** and run the test again. Three sentences below the results say what was wrong and what was used.
5. Select **Admin helper** and press **Deploy**. It tries to read the server's settings, so you see **Deploy refused** and the lines that caused it.

The numbers are measured on each run, so they change a little.

## What it does

| Part | What it does |
|---|---|
| Pick an app | Four small apps with their code. Three misbehave, one is refused |
| Limits for this app | The risky lines, what the AI changed, and boxes to set the limits yourself |
| What the neighbor felt | The shop's served and failed requests, and what happened to the other app |
| How the deploy check is tested | How many hand-written snippets the check judged correctly |
| Reset sample data | Clears your results |

## How the AI is kept honest

- **It can only make limits stricter.** Rules set the limits first. The lower of the rule and the AI's answer is used, so a bad answer cannot hurt a neighbor.
- **It cannot starve the app.** The AI is told the app's normal traffic, and the request rate stays at or above that, unless heavy traffic is the danger or the rule is already lower.
- **The page shows its effect.** It lists what the AI changed and any request rate that was overruled. The results show how many requests the app itself got.
- **It does not decide what runs.** Fixed patterns refuse an app. A refused app is never sent to the AI and never started.
- **It still works without AI.** If no model answers, or the answer cannot be used, the rules stand and the page says so.

![Product search: the limits the AI made stricter, and the shop with and without them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-app-runner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> H[Hono server]
  H --> C[Deploy check and rule limits]
  C <-->|code and normal traffic| M[Language model]
  H --> Q[Queue: one load test at a time]
  Q -->|limits off| S[One process: shop and noisy app]
  Q -->|limits on| N[Noisy app in its own limited process]
  Q -->|limits on| K[Shop in its own process]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, Node 22, Hono |
| Page | React 18, bundled with esbuild |
| Isolation | One Node child process per app |
| AI | Any service that speaks the chat completions format, set with `LLM_GATEWAY_URL` |
| Tests | The Node test runner |
| Database | None |

## Run it

Needs Node 22.

```bash
npm ci
npm run build
npm start      # then open http://localhost:8080
npm test
```

## Technical details

- **Isolation** (`src/runner.ts`): an app starts with an empty environment and a heap limit. The parent process enforces the time limit, the requests at once and the request rate. After three stops in a row it pauses the app for one second.
- **Memory limit:** it covers the JavaScript heap. Buffers outside the heap are not counted, so real hosting also needs a container limit.
- **Without limits:** both apps share one process with a 128 MB heap. A request fails after 2 seconds.
- **Load test** (`src/load.ts`): 4 seconds of steady traffic each way. Waiting time counts from when a request was due, so a frozen process cannot hide its queue. Failed requests stay in the figures.
- **Many visitors:** tests run one at a time, because two at once would spoil each other's numbers. The next one waits in a short queue.
- **Privacy:** results are tied to a random cookie and kept in memory for up to 300 visitors. A restart clears them. Visitors cannot send code.
- **Deploy check** (`src/limits.ts`): it looks for known patterns and is not a security boundary. `npm run eval` tests it on hand-written snippets, which says nothing about code it has not seen.
- **Not included:** containers or microVMs per app, network rules, separate file systems, and limits across many servers.
