# Classroom incident desk: ship it, own it, delete the dead code

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://classroom-incident-ownership-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Students hand in work over bad school wifi, and a release can break that without anyone
noticing. This app shows a lesson-submission service storing an answer twice, the alert that
follows, the cause, a write-up, and a clean-up of unused code.

**Live demo: [classroom-incident-ownership-desk.demo.tanglement.ai](https://classroom-incident-ownership-desk.demo.tanglement.ai)**

The students, the hour of logs and the code being cleaned are made up.

![A retried answer stored twice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/classroom-incident-ownership-desk/docs/main.webp)

## Try it

1. On **1 Ship**, keep release v142 and the flaky wifi box ticked, then press **Submit answer**. The same answer is stored twice.
2. Change the release to **v141 (key check on server)** and press **Submit answer** again. The retry gets the first write back.
3. Open **2 Own**. The chart shows the errors rising at the v142 deploy and a page at minute 47. Press **Investigate**, then **Draft postmortem**.
4. Open **3 Delete** and press **Delete unused**.

## Screens

| Screen | What it does |
|---|---|
| 1 Ship | Sends an answer with an idempotency key, and can ignore the first response and send it again |
| 2 Own | Shows the 5xx rate, the page, the findings and a postmortem draft |
| 3 Delete | Lists the unused code its scan finds in a four-file sample and removes it |

The page fires when both the 5 minute and the 15 minute burn rate pass 14.4 against a 99.5%
target. Early in the hour the windows are shorter.

## How the AI is kept honest

A model is used in one place: drafting the postmortem.

- **Code works out the findings before the model writes.** The model receives findings such as the release, the district, the duplicate count and the hypothesis, not the log lines. Limit: the hypothesis is fixed wording written for this one incident pattern.
- **A fixed template stands in when the gateway call fails.** With no gateway, an HTTP error, a timeout, an empty reply or one marked offline, the page shows the template. Limit: the template is also written around this incident.
- **The draft is labelled with its source.** The label reads "template" or names the gateway tier, if the gateway sends one. Limit: nothing checks the model's text against the findings, so read it before using it.
- **Drafts are capped on the server.** The server keeps a count of drafts per visitor id and refuses an eleventh within an hour. Limit: the browser makes up the id, and past 2,000 ids the server drops some counts.

![The incident findings and the postmortem draft](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/classroom-incident-ownership-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[server.ts on node:http]
  S --> St[store.ts: rows per visitor]
  S --> Sim[sim.ts: seeded logs] --> Slo[slo.ts: burn rate]
  Sim --> D[diagnose.ts] --> P[postmortem.ts]
  P -.optional.-> G[model gateway]
  P --> T[template]
  S --> F[corpus.ts]
  S --> C[deadcode.ts]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, `node:http` server |
| Page | React, bundled with esbuild |
| Data | held in memory, per visitor |
| AI | model gateway (chat completions format), optional |
| Tests | Jest and a type check |

## Run it

Needs Node.js 20 or later.

```bash
cd projects/classroom-incident-ownership-desk
npm install
npm run typecheck
npm test
npm run build
npm start   # http://localhost:8080 by default
```

Set `LLM_GATEWAY_URL` before `npm start` for model drafts. The request names no model and sends no API key.

## Technical details

- **Idempotency:** release v142 skips the repeated-key check that v141 makes. The page sends the release with each submission.
- **Privacy:** there is no sign-in. Submissions live in server memory under a visitor id the page sends. The gateway gets that id and the findings.
- **Limits:** the store keeps 500 visitors and drops the earliest created. A submission body over 20,000 bytes is rejected.
- **Data:** an hour of logs from a fixed seed, with one bad release at minute 40.
- **Dead code sweep:** it matches `function` and `const` declarations by a simple pattern and misses some forms. It runs on the built-in sample, not on your files.
- **Tests:** burn-rate paging, diagnosis, the store in both releases, the sweep, and the template and tier labels.
- **Not included:** a real pager, real production logs and stored data.
