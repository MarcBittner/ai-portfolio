# Selling a policy without charging twice

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://durable-quote-bind-workflow.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![PGlite](https://img.shields.io/badge/PGlite-4169E1)](https://pglite.dev/)

Selling a business insurance policy means pricing it, charging the card, issuing it and
emailing a certificate, and any step can fail halfway. This app runs the same cases
through a chain of events and through one journaled workflow, side by side.

**Live demo: [durable-quote-bind-workflow.demo.tanglement.ai](https://durable-quote-bind-workflow.demo.tanglement.ai)**

All businesses and money are invented. The payment processor, policy system and mailer are simulated.

![A crash after the charge, handled by both designs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/durable-quote-bind-workflow/docs/main.webp)

## Try it

1. Press **Read and price it**. The sample cleaning business is quoted $75.96 for one month.
2. Press **State not offered**. The quote is declined because liability cover is not filed in LA.
3. Press **Worker crashes after charging**. The event chain keeps two charges. The workflow resumes and keeps one.
4. Press **Replace the refund step with a dead-letter list**. The change is blocked: a rejected policy leaves the customer charged.
5. Press **Call bind_policy twice with the same key**. Both calls name the same workflow.

## What it does

The page runs top to bottom.

- **Ask for a quote in plain words:** a model or keyword rules read the request, and code prices it.
- **Break the bind:** seven cases, six of them with a fault or a repeat, each run on both designs with a trace.
- **Gate AI-written changes to the workflow:** four fixed sample changes are replayed against the seven cases.
- **Cut over in increments:** twenty sample binds are split between the two designs.
- **Bind from an AI agent over MCP:** the workflow answers tool calls from an agent.

## How the AI is kept honest

The model reads requests and comments on changes.

- **Business type, state and revenue from the model must be supported by the text.** Otherwise the keyword rules' value stands. Limit: the check does not know which of two dollar amounts is the revenue.
- **Premiums and declines come from code.** They use a made-up rating table. Limit: a wrong field that passes the check is used as if it were right.
- **The gate verdict comes from the replay.** The model's review is labelled as not used for it. Limit: the four changes are settings written in advance, and the diff shown is text.
- **With no model answer the page says so.** It falls back to keyword rules and gives no review. Limit: the rules know only the words listed for them.

![The gate blocking a change that drops the refund](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/durable-quote-bind-workflow/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  G[Agent over MCP] --> S
  S --> W[Workflow with journal]
  S --> E[Event chain]
  W --> P[Simulated processor, policy system, mailer]
  E --> P
  W --> D[(In-memory PGlite)]
  E --> D
  S -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node.js, using `node:http` |
| Page | One HTML file |
| Data | PGlite, in memory |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, not required |
| Tests | The `node:test` runner |

## Run it

Needs Node 22.18 or later. From the repository root:

```bash
cd projects/durable-quote-bind-workflow
npm ci
npm test
npm run typecheck
npm run eval
npm start
```

Then open http://localhost:8080.

## Technical details

- **Workflow:** each finished step is written to a journal. A resumed run skips the steps in it.
- **Keys:** in the workflow, a charge, a policy and a certificate each carry the workflow key plus the step name. This works because the simulated services honour keys.
- **Retries:** a temporary error gets up to five attempts, with waits that double. A declined card gets one.
- **Refunds:** the workflow refunds a charge when issuing the policy fails for good. A charge whose reply was lost on all five tries is not in the journal, so it is not refunded. A policy whose reply was lost that way stays issued after its refund.
- **Time:** simulated, so waits pass at once. There is one worker.
- **Agent binds:** reusing a key with other valid details returns the first workflow. Once 200 workflows are stored, agent binds are refused. A scenario, gate or cutover run starts from a cleared database.
- **Access:** there is no sign-in, and visitors share one database.
- **Tests:** 11 tests. `npm run eval` runs seven cases on both designs.
- **Not included:** a real processor, policy system or mail, and stored data.
