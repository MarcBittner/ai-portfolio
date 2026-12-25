# Sandbox fleet control plane

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sandbox-fleet-control-plane-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 20](https://img.shields.io/badge/Node-20-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

AI agents that change data pipelines need a separate place to run, and someone has to keep those
places healthy. This app creates them, restarts the ones that hang, stops the idle ones and rolls
out a new software image in stages.

**Live demo: [sandbox-fleet-control-plane-demo.tanglement.dev](https://sandbox-fleet-control-plane-demo.tanglement.dev)**

The sandboxes, hosts and tenants are invented and simulated. Nothing runs inside them.

![Two sandboxes with their state, image, host and actions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sandbox-fleet-control-plane/docs/main.webp)

## Try it

1. On the first sandbox press **Write file**, **Stop**, then **Resume**. The file comes back and the message shows a checksum.
2. Press **Hang**, then **+1 min**. The missed heartbeat restarts it. Press **+10 min** and idle sandboxes are saved and stopped.
3. Press **Reset**, then **Reach metadata IP**. The call is denied.
4. Pick `2026.12.3-open-net` and press **Run evals and start canary**: it is blocked. Pick `2026.12.4-leaky`, press it again, then **Bake stage and advance**: it is rolled back.
5. Pick `2026.12.2`, start it and press **Bake stage and advance** three times. It reads promoted.

## What it does

| Part | What it does |
|---|---|
| Sandboxes | Create, write a file, snapshot on stop, resume, hang and test a network address |
| Clock | Moves simulated time, which drives idle stops and memory limits |
| Image rollout | Pre-release checks, then stages at 5%, 25% and 100% |
| Hosts and quotas | Memory reserved per host, lose a host, and running sandboxes per tenant |
| Events | Up to 60 recent log entries |

## Why it is built this way

- **Time is simulated.** Idle stops and memory failures happen when you move the clock, so they can be tried in seconds and tested. The limit: nothing here measures a real machine.
- **An image is checked before the canary starts.** Five checks cover boot time, two addresses that must be denied, one that must be reachable, and a snapshot round trip. The limit: they read the image's settings, so a memory leak passes them.
- **A leaking canary is rolled back.** Each stage runs a calculation of memory growth from the image's settings. A leak stops the rollout, and running sandboxes on that image are stopped and moved to the stable one. The limit: it is a model, not a measurement of running sandboxes.
- **The metadata address is denied for an image with open traffic too.** The limit: the rule compares the exact text `169.254.169.254`, so another spelling of that address is not caught.
- **Page buttons, JSON API and agent tools share one action table.** The limit: **Reset** is separate, and there is no sign-in to tell callers apart.

![The rollout table after a leaking image was rolled back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sandbox-fleet-control-plane/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  G[Agent over MCP] --> S
  S --> A[Action table]
  A --> F[Fleet rules]
  A --> R[Staged rollout]
  R --> E[Image checks]
  R --> F
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript |
| Server | Node 20 built-in HTTP server |
| Page | One static HTML file |
| Tests | Node test runner |
| Container | Dockerfile on node:20-slim with a separate build stage |

## Run it

Needs Node 20 or newer.

```sh
npm ci
npm test
npm run eval
npm start   # http://localhost:8080
```

## Technical details

- **Limits:** quotas of 4 and 3 running sandboxes for the two tenants, three hosts of 2048 MB, and at most 40 sandboxes per fleet. The fourth hang or memory overrun quarantines a sandbox.
- **Recovery:** a restarted sandbox gets the files of its last snapshot, or the clean image. Work after the snapshot is lost.
- **Sessions:** state is in memory, one fleet per `x-session` value, read up to 64 characters, and the oldest is dropped past 200.
- **API:** `GET /api/state`, `POST /api/actions/<name>`, `POST /api/reset`, `POST /mcp` with `tools/list` and `tools/call`, and `GET /health`.
- **Tests:** snapshot restore, quotas, idle and hang handling, host loss, blocked addresses, rollout outcomes and the API with MCP.
- **Not included:** real containers or virtual machines, real network filtering, saved state and sign-in.
