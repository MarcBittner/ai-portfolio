# Claim audit app with a staged release console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payer-app-release-console.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A health plan wants to catch claims that may be paid wrongly, and to change that tool
without breaking it. This app flags suspect claims for a person to decide, and shows a
staged release that stops when the numbers go bad.

**Live demo: [payer-app-release-console.demo.tanglement.ai](https://payer-app-release-console.demo.tanglement.ai)**

All claims, members and release figures are invented.

![Review queue with four flagged claims](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payer-app-release-console/docs/main.webp)

## Try it

1. On **1 · Review queue**, press **Uphold** on claim C-1002. The recoverable total becomes 140 dollars.
2. Open **2 · Platform data**. Press **Read claim lines (exposed)**, then **Read network status (not exposed)** twice. The missing field is listed once as a gap.
3. Open **3 · Ship and roll back**. Press the Deploy v1.5.0 button, then **Widen traffic** twice. At 25% the error rate and latency break their limits and the deploy halts.
4. Press **Roll back**.
5. Press the Deploy v1.5.1 button, then **Widen traffic** three times. It reaches 100% and becomes the live version.

## What it does

- **Review queue:** flagged claims with the rule, the reason, the amount at risk and your decision.
- **Platform data:** the datasets and their fields, two sample reads, and the gaps flagged so far.
- **Ship and roll back:** three versions, a traffic table, the halt, the rollback and a log.

## Why it is built this way

- **Recovery counts upheld findings.** Plain rules flag a duplicate, a separately billed lab test, too many therapy units and a short top-level visit. A flag adds to the recoverable total when a reviewer upholds it.
- **A missing field is recorded as a gap.** The audit rules ask a named dataset for named fields. A read with unknown fields returns a gap entry for the first of them and lists it once. The state call still sends the raw claim list, so this is a pattern, not access control.
- **A deploy halts when a step breaks the limits.** The limits are 1% errors and 400 ms at the 95th percentile. The figures are written into each version, so the outcome is the same each run.

![A halted deploy with the roll back button and the log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payer-app-release-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|x-session header| S[node:http server]
  S --> A[Audit rules]
  A --> P[Dataset query]
  P --> D[(Invented claims in code)]
  S --> R[Release state machine]
```

## Stack

| Layer | Choice |
|---|---|
| Web | React, bundled with esbuild |
| Server | TypeScript on Node, `node:http` with no framework |
| Data | In memory |
| Tests | The Node test runner: rules, gaps, release states and the API |

## Run it

Needs Node 20.

```bash
npm ci
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Simulated:** a deploy changes a version label and scripted figures. It does not change the running code or move real traffic.
- **State:** each page load gets its own in-memory state. It is dropped after 30 minutes without use, when the next request arrives, or when the server restarts. Past 200 held, a new one also pushes out the one created first. **Reset** clears it.
- **Release rules:** a second deploy cannot start while one is in progress. A halted one can be rolled back, or replaced by starting another.
- **Not included:** sign-in, a database, a real data platform, real monitoring or real traffic.
