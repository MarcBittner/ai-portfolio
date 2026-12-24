# Tenant Change Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tenant-change-gate-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![Node 20](https://img.shields.io/badge/Node-20-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

One platform serves many clinics, so a careless database change can break all of them at once.
This app rolls a change out in three waves and refuses steps that skip a wave, ignore a held health check or contract early. It also checks a planned
change against rules written in the team's own documents.

**Live demo: [tenant-change-gate-demo.tanglement.ai](https://tenant-change-gate-demo.tanglement.ai)**

All clinics, changes and documents are invented.

![The rollout board with one change, its waves and the state of each clinic](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-change-gate/docs/main.webp)

## Try it

1. On **Rollout board**, in the card for `M-014`, press the button that runs EXPAND on the cohort wave. It is refused with `WAVE_ORDER`, because the canary has not gone first.
2. Run EXPAND on the canary, then the cohort, then everyone. The last one is refused with `WAVE_UNHEALTHY`: one clinic has an error rate of 3.2%. Press **Run RB-08 (drain errors)** and try again. It goes through.
3. Under `M-015`, press **Roll back** on the first clinic. It is refused with `IRREVERSIBLE`.
4. Set **Calling as** to **Implementation engineer (tenant lane)**. The board now lists one clinic, and running a wave is refused with `FORBIDDEN_LANE`.
5. On **Change check**, set **Lane** to `TENANT` and press **Check change**. The verdict is BLOCKED. Type `RFC-012` into **RFC id** and check again. It is CLEAR.

## Screens

| Screen | What it does |
|---|---|
| Rollout board | Two database changes, their phase per clinic, and the health of each clinic |
| Change check | A form for a planned change, with the verdict and, for most findings, the document behind it |
| Rules and docs | The documents, each with its rules as data |

## Why it is built this way

- **A wave waits for the one before it.** The earlier wave must have finished the same phase, and its clinics must be at or under a 1% error rate. Limit: a sick clinic holds back the next wave, not its own. Its wave could still move on to the next phase.
- **The last phase waits for the whole fleet and is not undone.** CONTRACT drops old data or tightens a column, so it is refused until the clinics have all finished BACKFILL, and it has no rollback. Limit: earlier phases can be rolled back in a bad order. The canary went back one step while the cohort stayed ahead.
- **A tenant caller sees one clinic.** The server filters the list and refuses rollout actions. Limit: the lane and the clinic come from request headers and there is no sign-in, so a caller can claim to be the platform.
- **Most change check rules are read from the documents on screen.** People and coding agents get the same text. Limit: it checks that an RFC exists, not that it fits. `RFC-009` clears the same change. The rollout rules, and the rules for an unknown RFC or runbook, are in code.

![A blocked change with the rule that fired and the document it comes from](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-change-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|lane and tenant headers| G[NestJS GraphQL API]
  G --> L[Lane check]
  L --> E[Rollout rules]
  G --> C[Change check]
  D[RFCs, runbooks, skills] --> C
  E --> S[(State per session in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, NestJS on Express |
| API | GraphQL with a written schema, served by Apollo |
| Page | One HTML file with plain script |
| Data | In memory, one copy per session |
| Tests | Jest and `supertest` |

## Run it

Needs Node 20 or later.

```bash
cd projects/tenant-change-gate
npm ci
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** the browser keeps a random session id, and each session has its own data. The server holds up to 300 sessions and drops the oldest first. A request without an id uses a shared session.
- **Limits:** the SQL on the board is shown, not run. A tenant caller can still see which phase comes next for each wave. The change check trusts the lane typed in the form.
- **Runbooks:** `RB-08` lowers one clinic's error rate in memory. It is the only runbook that can be run here.
- **AI:** no model is called. The rules are written so that a coding agent could read them.
- **Tests:** 9 tests cover wave order, the health hold, early CONTRACT, rollback, lanes, separate sessions and the document rules.
- **Not included:** a real database, real monitoring, sign-in, and approval of the documents themselves.
