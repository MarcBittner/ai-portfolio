# Charger problems at electric truck depots

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://charging-depot-stall-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-API-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

Electric trucks charge at the depot and need enough power before they leave. This board watches
120 simulated chargers, flags problems and drafts a fix when asked, which waits for an operator.

**Live demo: [charging-depot-stall-agent.demo.tanglement.ai](https://charging-depot-stall-agent.demo.tanglement.ai)**

The depots, trucks and readings are invented. No real charger is contacted.

![The depot board with a stalled charger and the proposed restart](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/charging-depot-stall-agent/docs/main.webp)

## Try it

1. With the clock paused, press **Start over**, then **Play**. After about ten seconds press **Pause**. BAY-07 and RIV-12 are flagged, along with NOR-18.
2. On BAY-07 press **Ask the agent**. A proposed action appears with its charger commands. Press **Approve**.
3. Do the same on RIV-12. The usual proposal moves the truck to a free charger at that site.
4. Do the same on NOR-18, which is on course to leave short. If the proposal is raise-priority, approving it gives that truck priority.
5. Press **+15 min**. RIV-05 is flagged because it stopped reporting. Then choose **Svenska** under **Locale** to change how the clock and the depot figures are written.

## What it does

| Part | What it does |
|---|---|
| Play and +15 min | Move the depot clock forward until the simulated day ends |
| Depot panels | One tile for each charger, with the site's power draw against its limit |
| Open alerts | Flagged chargers, the drafted action, its commands, and approve or reject |
| Operator decisions | A log of recent decisions |
| Detector and gate eval | Labelled charger snapshots and model replies scored by the same code |

## How the AI is kept honest

- **Code decides what is wrong.** Rules flag a silent charger, a fault with a truck plugged in, and a stall. The limit: they are fixed thresholds tried on made-up data, and an approved ticket or notice silences that alert.
- **The model's action is checked.** It has to be on the list for that problem, and a move has to name a free charger at the same site. A failed check shows the rules plan and the reason. The limit: what the note says is not checked for truth.
- **A proposal changes nothing until someone approves it.** **Approve** applies the drafted action. The limit: there is no login, so whoever holds the page is the operator.
- **The label says who wrote the plan.** It says whether a model drafted the plan or the rules plan was used. The limit: the model's name is whatever the gateway sends, if any.

![The operator log after approving three proposals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/charging-depot-stall-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|GraphQL| S[Node server]
  S --> F[Simulated depot per browser]
  F --> D[Detection rules]
  D --> A[Agent]
  A --> G[Model gateway, optional]
  G --> C[Action check]
  S --> F
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, run directly, with `graphql` 16 over `node:http` |
| Page | One HTML file with its script inline |
| Data | In memory, with no database |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | `node:test` and a detector and gate evaluation |

## Run it

`package.json` asks for Node 22.18 or later.

```bash
npm ci
npm run typecheck
npm test
npm run eval
npm start   # then open http://localhost:8080
```

## Technical details

- **Detection:** offline after 15 minutes without a report.
- **Power:** priority sessions are served first from the site's power limit.
- **Commands:** shown as text and not sent anywhere.
- **Model calls:** `/v1/chat/completions` with no key and no model name. Without a gateway the rules plan is used.
- **Privacy:** the gateway receives facts about the flagged charger, the allowed actions, the id of a free charger and an `x-visitor-id` header.
- **State:** at most 300 browser sessions are kept, and a GraphQL request over 8000 characters is refused.
- **Not included:** no real chargers and no accounts.
