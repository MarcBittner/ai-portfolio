# File each tax return once

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://billing-webhook-filing-once.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-22-339933?logo=nodedotjs&logoColor=white)
![PGlite](https://img.shields.io/badge/database-PGlite-4169E1)

A billing system says a month is closed, and a sales tax return has to be filed. Messages
repeat and replies get lost. This demo breaks that path on purpose and counts the returns
the tax authority received.

**Live demo: [billing-webhook-filing-once.demo.tanglement.ai](https://billing-webhook-filing-once.demo.tanglement.ai)**

All data is invented and the tax authority is simulated.

![A failed filing and the returns count](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/billing-webhook-filing-once/docs/main.webp)

## Try it

1. The page opens on **Replay the webhook**: three deliveries, and the authority received 1 return.
2. Untick **Protections on**. The same deliveries now file 3 returns. Tick it again.
3. Press **Reply gets lost**, then **Worker crashes mid-filing**. The retry gets the first receipt back instead of filing again.
4. Press **Amount changes after filing**. The count stays at 1 and the filing shows "needs amendment".
5. Press **Bad tax id**, then **Try a blind retry instead**, which is blocked. Press **Ask the model**. If the **Approve** button is enabled, press it and the return is filed.

## What it does

| Part | What it does |
|---|---|
| Failure buttons | Eight failures, each with a short story |
| Filings and What happened | The queue and the log of the last scenario run |
| Dead-letter triage | A proposed action for a filing on the dead-letter list |
| All failures, protections on and off | Each failure with protections on and off |
| MCP server | Two read-only tools, `list_filings` and `get_filing` |

## How the AI is kept honest

A model reads the error and proposes one action. Code decides whether it may run.

- **The model picks from three actions.** They are use the tax id on record, retry and escalate. Limit: the reply need not be valid JSON; the code reads the action field from the text.
- **The model supplies no tax id or amount.** For the sample merchant, the corrected id comes from a record in the code. Limit: there is one record, and odd merchant names can confuse the lookup.
- **Retry is allowed when the error text says "timed out" or 503.** Other retries are blocked. Limit: the rejection quotes the tax id, so an id of 503 gets through.
- **A repeated filing reuses the first receipt.** With protections on, the authority is sent a key made of merchant, state and period. Limit: it is one joined string matched exactly, and a real authority would have to support such keys.
- **With protections on, a changed amount is flagged, not filed again.** Limit: it needs a new event id, and the demo does not file the amendment.

![A blocked retry and a checked proposal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/billing-webhook-filing-once/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[Webhook] --> S[Signature check]
  S --> Q[Inbox and queue tables]
  Q --> K[Worker]
  K --> A[Simulated authority]
  K --> D[Dead-letter list]
  D -.optional.-> M[Model endpoint]
  M --> G[Code check]
  D --> R[Keyword rules]
  R --> G
  G --> P[Approval]
  P --> Q
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node 22 |
| Database | PGlite, which runs inside the process |
| Page | One HTML file with an inline script |
| AI | A call, when configured, to a `/v1/chat/completions` endpoint |
| Tests | The Node test runner |

## Run it

Needs Node 22.18 or later.

```bash
cd projects/billing-webhook-filing-once
npm ci
npm test
npm run eval
npm start        # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` before `npm start`. Without it, keyword rules make the proposal.

## Technical details

- **Intake:** `POST /webhooks/billing` checks an HMAC signature. The secret is published in `src/engine.ts` on purpose, so this demo's check does not keep strangers out.
- **One transaction:** the inbox row and the queued filing are saved together.
- **Retries:** waits grow with each attempt, in simulated time. An error on the fifth attempt goes to the dead-letter list. A crashed job is taken again after 30 seconds.
- **Approval:** `POST /api/approve` has no login. The code check still applies.
- **Privacy:** with a model, the error text, the tax id sent and whether a record exists go to the endpoint.
- **Limits:** POST bodies over 16 KB are refused. The webhook answers 429 once 200 filings are stored. The database is in memory, shared by visitors, and there is one worker.
- **Tests:** 9 tests, plus an eval that runs all eight failures with protections on and off.
- **Not included:** a real tax authority, billing platform or filing partner.
