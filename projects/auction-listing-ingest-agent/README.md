# Repair a partner's changed listing feed

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://auction-listing-ingest-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Auction houses and dealers send vehicle listings in their own file shapes, and change them
without warning. Someone then has to work out the new columns by hand. This app holds a
broken feed, proposes a new column mapping and waits for your approval.

**Live demo: [auction-listing-ingest-agent.demo.tanglement.ai](https://auction-listing-ingest-agent.demo.tanglement.ai)**

The partners, vehicles and prices are invented.

![A halted feed with the proposed field changes and their evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/auction-listing-ingest-agent/docs/main.webp)

## Try it

1. Under "Try this", pick "Dealer B renames columns and quietly switches to kilometres" and press **Receive feed**. The feed is halted and the missing fields are named.
2. Press **Propose a fix**. A table shows each changed field and why. The odometer row is marked "cross-feed": cars also listed elsewhere only agree after converting kilometres to miles.
3. Press **Approve and re-ingest**. The catalog is rebuilt and the audit log records the new mapping version.
4. Press **Reset demo**, pick "Venue C sends only new lots with two unlabelled price columns", then receive and propose. With a model set and its box ticked, it is asked. If its answer is one of the candidate column names, the proposal needs a careful look; otherwise the agent abstains.
5. Reset again and try "Dealer B stops sending a price". The agent abstains, and the approve button is off.

## Screens

| Screen | What it does |
|---|---|
| Pipeline | Feed status, a change to try, the proposed fix, the merged catalog and the audit log |
| Eval | Runs known feed changes and counts right, abstained and wrong fixes |

## How the AI is kept honest

- **A received feed that fails too often is held.** When more than a quarter of its records fail validation, it is not published on receipt. Limit: kilometres sent in an unchanged miles column pass, and approving a proposal does not repeat this test.
- **Code tries first.** Column names and value shapes are tried before the model, and so are matching cars in other feeds once code has found the chassis column. Limit: a model's pick is compared with other feeds for price and mileage alone, once code has the chassis column and two or more cars match. Otherwise shape and ranges are the check.
- **The mapping changes when you approve.** An abstained proposal cannot be applied. Limit: there is no sign-in, so whoever uses the page can approve.
- **The page says whether the model was asked.** It reports a call that failed. Limit: its "not asked" message can give the wrong reason.

![The model's price pick marked as needing a careful look](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/auction-listing-ingest-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Partner feed file] --> V[Parse, map and validate]
  V -->|passes| C[Merged catalog]
  V -->|halted| H[Healer: names, shapes, other feeds]
  H -.-> M[Optional model]
  H --> A[Your approval]
  M --> A
  A --> V
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node.js, built-in `http`, no runtime dependencies |
| Page | HTML, CSS and JavaScript |
| Model | Over HTTP to the address in `LLM_GATEWAY_URL`, when set |
| Tests | `node:test` and an offline eval with a pass gate |

## Run it

Use Node.js 20. On Node.js 22 the `npm test` script fails to find the tests.

```bash
cd projects/auction-listing-ingest-agent
npm ci
npm test
npm run eval
npm start
```

Then open http://localhost:8080. `npm test` builds the code that `npm start` runs.

## Technical details

- **Mapping:** a mapped field has a source path and one of four transforms: none, kilometres to miles, pounds to dollars or euros to dollars.
- **Healer:** `src/heal.ts` keeps mappings that still fit, matches renamed ones and tests number columns against other feeds. It abstains when a required field has no source or under 90% of records pass.
- **Model:** it sees candidate column names with a few of their values, and is asked about at most four open fields.
- **Privacy:** state is kept in the server's memory under an id saved in the browser. With a model set, the visitor's address is passed on with the request.
- **Eval:** 7 kinds of change and an unchanged control on three feeds, plus one unclear case. The changes and the healer were written together, so it catches regressions and says little about real partner files.
- **Not included:** real partner feeds, uploading your own file, sign-in and storage.
