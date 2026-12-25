# Satellite voice incident desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://satellite-voice-incident-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A phone service that carries calls over satellite can bill a call twice, fail to sign a handset in,
or let an incoming call ring out. This desk replays four faults, shows the call messages and logs, names the cause and lets you test the fix.

**Live demo: [satellite-voice-incident-desk-demo.tanglement.dev](https://satellite-voice-incident-desk-demo.tanglement.dev)**

All callers, numbers and tickets are invented, and the network is simulated.

![The desk with a duplicate PSTN leg: the failed result, the cause quoted from the logs and the call ladder](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/satellite-voice-incident-desk/docs/incident-desk.webp)

## Try it

1. The ticket INC-4117, **One call, two PSTN legs**, opens at a 1200 ms **Satellite round trip**. The result reads FAIL with 2 PSTN legs billed, and **Root cause, read from the logs** quotes the lines that show it.
2. In **Call ladder**, select an **INVITE** row to read the SIP message.
3. Tick **Absorb INVITE retransmissions by transaction**. The result turns to PASS with one leg.
4. Untick it, drag **Satellite round trip** to 300 ms, and the fault is gone. Press **Check all link speeds** to see where it starts.
5. Drag **Satellite round trip** back to 1200 ms, choose INC-4130, **Incoming PSTN calls ring out**, and press **Draft incident report**. The report gives the impact, root cause, evidence and permanent fix.

## What it does

| Ticket | Fault | Fix you can switch on |
| --- | --- | --- |
| INC-4117 | A repeated INVITE opens a second PSTN leg | Match the repeat to its transaction |
| INC-4123 | The sign-in challenge expires in flight | Longer nonce lifetime |
| INC-4130 | The hold timer runs out and the caller is turned away | Hold the call until REGISTER arrives |
| INC-4138 | Provider webhooks arrive late and twice | Event ids and a status that moves forward |

## Why it is built this way

- **Three faults come out of the call simulation.** The handset's REGISTER and outbound INVITE are resent on the RFC 3261 timer T1 and sign-in uses digest authentication, over a virtual clock with a set round trip. The limit: it is a subset of SIP, and the webhook ticket replays a fixed script.
- **The cause is read from the logs.** The diagnosis function takes the log lines and not the ticket number. It knows these four patterns and no others.
- **A replay gives the same result each time.** The clock is virtual and there is no random loss. A real link loses packets and varies, which this does not model.
- **The fix is checked at six round trips.** The sweep runs 80, 300, 600, 900, 1200 and 1800 ms. A pass says nothing about speeds between or beyond them.

![The incident report drafted for the ringing-out ticket, below its check at six link speeds](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/satellite-voice-incident-desk/docs/incident-report.webp)

## Architecture

```mermaid
flowchart LR
  A[App handset] <-->|SIP over simulated satellite| S[Signaling service]
  S <--> T[PSTN trunk]
  S --> P[Push worker] --> A
  V[Telephony provider] -->|status webhooks| S
  S --> L[Structured logs with trace id] --> D[Diagnosis and report]
```

## Stack

| Part | Choice |
| --- | --- |
| Service | TypeScript on Node.js, built-in HTTP server |
| Page | HTML, CSS and plain JavaScript |
| Tests | Vitest |
| Container | Dockerfile on node:22-alpine with a separate build stage |

## Run it

Use Node.js 22, as the Dockerfile does.

```sh
npm ci
npm test
npm run build && npm start   # http://localhost:8080
```

## Technical details

- **Endpoints:** `GET /health`, `/api/incidents`, `/api/run`, `/api/sweep` and `/api/report`. The last three need `incident` and `rtt` (40 to 2000); run and sweep also take `fix`, and the sweep uses its own six speeds. The report is plain Markdown text.
- **Data:** nothing is stored. Each request builds its own run in memory.
- **Not included:** a real SIP server or border controller, RTP or WebRTC media, codecs, a database, queues, cloud services and real push or telephony providers. The log names stand for the parts they model.
- **Tests:** `test/incidents.test.ts` covers each fault with and without its fix, the digest calculation, the report, and the health, page and run routes.
