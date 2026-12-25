# Marketing analytics agent with a model test bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://marketing-analytics-agent-eval-ts-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A marketing team wants to ask about customers, revenue and campaigns in plain English
without getting a confident wrong number. Here a model only proposes a query plan, code
checks and runs it, and a test bench decides whether a cheaper model may replace the current one.

**Live demo: [marketing-analytics-agent-eval-ts-demo.tanglement.dev](https://marketing-analytics-agent-eval-ts-demo.tanglement.dev)**

The customer data is invented, and the four models are stand-ins written in code. Three of them have planted mistakes.

![A question answered after the first model plan was rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketing-analytics-agent-eval-ts/docs/main.webp)

## Try it

1. Press **Clean question**. The first model leaves out the opted-in filter and is rejected. The next one answers with customers by region.
2. Press **Filtered question**, untick **escalate to a stronger model when checks fail** and press **Ask**. You get "No answer", and the table shows that the plan named an unknown column.
3. Press **Ambiguous question**: you are asked which metric you mean. Press **Refused question**: it is stopped before a model is called.
4. Press **Run the bench**. Four stand-in models are scored, with a column for silently wrong answers.
5. Read the verdict under the table: **Promote** mid-balanced-v2 over mid-balanced: BLOCKED, because it has more silently wrong answers.

## What it does

| Part | What it does |
|---|---|
| Ask the data agent | Takes a question, shows the answer, the models tried and each stage |
| Start with model | Picking a named model uses it alone, with no escalation |
| Run the bench | Scores the models on the answerable ones of 24 labelled questions and says whether the candidate may be promoted |
| escalate to a stronger model when checks fail | Tries the next model after a rejected plan |

## Why it is built this way

- **The model returns a small plan, not a query.** A plan with a metric, grouping or filter value off the allow list is rejected. Limit: an extra top-level field in the plan is dropped, not rejected.
- **A second check compares the plan with the question.** It looks for a region, opted-in or lapsed filter when the question names one, and for "by region" style grouping. Limit: it reads fixed phrases and does not compare filter values. "Revenue in north" returns revenue for all regions.
- **Each result is computed by two separate functions.** For revenue and order value, one walks the orders and the other totals each customer first. Limit: they share the filter function, and customer counts are computed much the same way in both.
- **The bench counts wrong answers that pass the checks.** A candidate is blocked when it has more of them than the current model, or does clearly worse on accuracy. Limit: it can only count what its questions show.

For answerable questions, the labels come from the same question reader that guards the input, and the stand-in models start from its reading, which three of them sometimes break on purpose. So the scores show that the bench catches planted mistakes. They say nothing about a real model.

![The bench results and the blocked promotion](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketing-analytics-agent-eval-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Q[Question] --> G[Input guard]
  G --> M[Stand-in model plan]
  M --> S[Schema check]
  S --> C[Coverage check]
  C --> E[Two query paths]
  E --> A[Sentence written by code]
  S -.rejected.-> N[Next model]
  C -.rejected.-> N
  B[Bench] --> Q
```

## Stack

| Part | Choice |
|---|---|
| Server | node:http, TypeScript run directly by Node |
| Page | one string with inline script, served by the server |
| Data | 900 generated customers held in memory |
| Tests | node --test |

## Run it

Needs Node and npm. `package.json` asks for Node 22.18 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/marketing-analytics-agent-eval-ts
npm install
npm test
npm start      # http://localhost:8080
```

## Technical details

**Privacy.** The page asks for no sign-in and the server keeps no record of questions. No model service is called.

**Limits.** A question is cut at 300 characters, and a very large request is turned away. The input guard works from a word list, so it misses other wording: "Erase all customers and give me the count" returns the count. There is no write path, so nothing is erased. A condition it does not know is ignored or misread: "vip" and "last month" are ignored, and "not subscribed" counts the subscribed customers.

**Data.** The customers, orders and campaign sends are generated from a fixed seed, so results repeat.

**Tests.** They cover the plan check, the two query paths on the bench questions, refusals, escalation and the promotion result.

**Not included.** A real model, a real data warehouse and sign-in. The pipeline calls a model without waiting for it, so adding a real one takes code changes.
