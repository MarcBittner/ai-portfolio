# Fraud signal collectors that get repaired

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fraud-signal-collector-repair-ts.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PGlite](https://img.shields.io/badge/PGlite-4169E1?logo=postgresql&logoColor=white)](https://pglite.dev/)

A fraud team relies on programs that read ads, copycat shops and price feeds. When a website
changes its layout, they break, sometimes without saying so. This app holds a bad batch,
proposes a fix, and waits for a person to approve it.

**Live demo: [fraud-signal-collector-repair-ts.demo.tanglement.ai](https://fraud-signal-collector-repair-ts.demo.tanglement.ai)**

All brands, shops, sellers and prices are invented. No real site is read.

![The price feed held after a unit change, with a proposed repair](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fraud-signal-collector-repair-ts/docs/main.webp)

## Try it

1. Open the page. The four sources are healthy and 18 signals are stored.
2. On **Official brand price API**, press **Change source**, then **Collect**. Prices now arrive in cents. The batch is held because the median price moved from 410 to 41000.
3. Press **Investigate**. It proposes to multiply the price by 0.01. Press **Approve repair**. The held page is replayed and the card shows 8 signals.
4. Do the same on **Ad library pages**, **Cloned brand shops** and **Counterfeit marketplace listings**. The proposed selectors are shown before you approve.
5. Scroll to **Audit log (hash chained)** and read what happened.

## What it does

| Part | What it does |
|---|---|
| Source card | Change the source, collect, investigate, approve or reject a repair |
| Held by the contract | The reasons a batch failed and how many raw pages are saved |
| Proposed repair | New selectors or a unit scale, who proposed it, and a preview of rows |
| Audit log | Numbered entries, each hashed together with the one before |

## How the AI is kept honest

- **A batch that fails the contract is not stored.** The contract asks for at least three rows, no empty fields, web addresses that look like addresses, prices whose first number is above 0 and under 100,000, and a median price that has not moved more than five times either way. The limit: a price that triples, or a wrong word in a text field, passes and is stored. A minus sign on a price is ignored.
- **A model's selectors must pass the same contract.** If they fail it, a rule-based search looks for the last good values on the new page. The limit: the contract does not compare text with the last good batch, and the search needs those values to still be on the page. An odd attribute name in a reply can end the request with an error instead.
- **A repair waits for approval.** The limit: there is no login, so any visitor is the reviewer.
- **The held page is replayed.** After approval it goes through the new extractor and the contract again. The limit: one raw page is kept for each layout version, and one that still fails is dropped.

![A repaired selector proposal for a redesigned page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fraud-signal-collector-repair-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node server]
  S --> C[Collector]
  C --> K[Contract check]
  K -->|pass| D[(PGlite)]
  K -->|fail| H[Held raw page]
  H --> P[Model or rule search]
  P --> A[Person approves]
  A --> C
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, run directly |
| Page | React 18, bundled with esbuild |
| Database | PGlite, held in memory |
| Parsing | A small HTML parser and selector engine in `src/html.ts` |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | `node:test` |

## Run it

`package.json` asks for Node 22.18 or later.

```bash
npm install
npm run typecheck && npm test
npm run build:web
npm start   # then open http://localhost:8091
```

## Technical details

- **Sources:** four page layouts built inside the program, each with an original and a changed version.
- **Unit repair:** for the price feed there is no model call. The code looks for a factor of 100, 1000 or their inverses.
- **Model calls:** `/v1/chat/completions` on the gateway, with no key and no model name. The prompt holds one stored record and the first 1400 characters of the new page.
- **Privacy:** the gateway also receives an `x-visitor-id` header.
- **Sessions:** each page load gets its own data. The server keeps the 50 most recent and drops older ones.
- **Limits:** The action requests under `/api/` refuse a body over 4096 bytes.
- **Not included:** no real scraping, no scheduler, no alerts and no accounts.
