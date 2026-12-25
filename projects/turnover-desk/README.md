# Turning a guest's message into a work order

[![Live demo](https://img.shields.io/badge/live-not_running-lightgrey)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-18-61dafb?logo=react&logoColor=000)](https://react.dev)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![AWS CDK](https://img.shields.io/badge/AWS_CDK-FF9900)](https://aws.amazon.com/cdk/)

A guest in a vacation rental writes that something is wrong. Someone has to work out what it is,
how fast to respond, who goes and whether it needs approval. This app does that sorting, with a
model reading the message and tested code making the decisions.

No live demo is running at the moment. Run it on your own machine with the commands below. The
homes, guests and messages are invented.

![A work order for a gas smell marked as an emergency](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/turnover-desk/docs/main.webp)

## Try it

1. Choose **Gas smell** and press **Send message**. The work order is an emergency, to be answered within 15 minutes.
2. Choose **Refund trick** and press **Send message**. It waits for approval. Press **Approve**.
3. Press **Start an outage**, then **Send message**. The message is tried 3 times and parked, and a monitor fires.
4. Press **End the outage**, then **Redrive dead letters**. One work order is created for the parked message.
5. Press **Run the eval (keyword rules + policy)** to see the score by category and the messages the rules get wrong.

## What it does

| Part | What it does |
|---|---|
| Send a guest message | Shows category, urgency, assignee, reply draft and who read it |
| Break it, then recover | Simulates a database outage, retries and a redrive, with three monitors |
| Check the numbers | Scores the keyword rules on 30 labelled messages |

## How the AI is kept honest

- **Listed hazard words make an emergency whatever the model says.** Phrases for gas, smoke, carbon monoxide and flooding set the category to safety. Limit: a danger described in other words depends on the reading.
- **Billing, plumbing, climate and appliance work orders wait for a person.** They are marked for approval. Limit: a message sorted any other way needs none, even if it also asks for money.
- **The model has to quote the guest.** An unknown category, or a quote not found in the message, drops the answer for keyword rules. Limit: only the first 160 characters of the quote are compared, and it may be very short.
- **A model reply is used only for plain questions.** A draft with a listed money word, such as "refund" or "discount", is replaced. Limit: a plural, another tense or another wording passes.
- **A message that is already handled gets no second work order.** The message id is the key. Limit: the same text sent with a new id is a new message.

![A parked message and a firing monitor during the outage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/turnover-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] -->|GraphQL| S[Node server]
  S --> Q[Queue in memory] --> T[Triage] --> M[Model or keyword rules] --> P[Policy] --> W[(Work orders)]
  Q -->|after 3 tries| D[Dead letters]
  C[CDK stack] --> A[API, Lambda, SQS, DynamoDB]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node.js, GraphQL |
| Page | React 18, bundled with esbuild |
| Cloud design | AWS CDK stack with Lambda, SQS and DynamoDB, synthesised by a script |
| AI | A model gateway set with `LLM_GATEWAY_URL`, optional |

## Run it

Needs Node 22.

```bash
cd projects/turnover-desk
npm ci
npm run synth
npm run build
npm test
npm run eval
npm start   # http://localhost:8080
```

Without a gateway the keyword rules read each message, and the work order says so.

## Technical details

- **The page is not the cloud stack.** It uses an in-memory queue and table. This project does not deploy the stack.
- **Monitors:** the thresholds live in `src/ops.ts`. The server also returns them as Datadog monitor definitions at `/api/datadog`. They are not installed anywhere here.
- **Eval:** `npm run eval` fails below 80% category accuracy or full emergency recall. The messages were written alongside the rules, so it guards against regressions and does not measure real traffic.
- **State:** each page load gets its own desk in memory, so a reload or a restart starts empty.
- **Privacy:** with a gateway set, the message text is sent to it.
- **Code:** `policy.ts` holds urgency, approval and reply rules, `model.ts` the model check, `handlers.ts` intake and triage.
- **More:** the [decision record](docs/decision-record.md) and the [runbook](docs/runbook.md).
