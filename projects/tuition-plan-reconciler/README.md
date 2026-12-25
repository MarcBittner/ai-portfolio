# Charge tuition once and explain every cent

[![Live demo](https://img.shields.io/badge/live-not_running-lightgrey)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-18-61dafb?logo=react&logoColor=000)](https://react.dev)
[![PGlite](https://img.shields.io/badge/PGlite-4169E1)](https://pglite.dev/)

A student pays a tuition installment, a message is sent twice or lost, and the account ends up
wrong. This app breaks that payment path on purpose, checks that the card is charged once, and
names the cause of each difference between the bank and the school at the end of the day.

No live demo is running at the moment. Run it on your own machine with the commands below. All
students and money are invented, and the processor, bank and school system are simulated.

![The end of day with each difference named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tuition-plan-reconciler/docs/main.webp)

## Try it

1. The page opens on **Webhook retried**: one charge and one payment on the account.
2. Untick **Protections on**. The account now shows three payments. Tick it again.
3. Try **Charge times out**, **Student clicks Pay twice** and **Refund arrives first**.
4. Scroll to the end of day. The bank and the school disagree, and Unexplained is $0.00. Press **Explain** on the missing payment, then **Approve: replay the processor event**. The row clears.
5. Press **Explain** on the entry with no payment behind it. The fix on offer is to send it to a person.

## What it does

| Part | What it does |
|---|---|
| Failures | Runs six payment failures with protections on or off and shows the trace |
| End of day | Compares processor, bank, ledger and school records, then explains and fixes a difference |
| Checks | Shows each failure's result and the outcome of the random runs |

## How the AI is kept honest

- **Code names the cause and allows the action.** A model only proposes a fix and writes a note. Sending to a person is allowed for any difference. Limit: the causes are the ones written in `reconcile.ts`.
- **A person approves each change.** The model call changes no record. Limit: the demo has no sign-in, so anyone can approve.
- **The model's note is checked against the dollar amount on record.** A note quoting a different plain `$` amount is replaced. Limit: it is a simple pattern, so other ways of writing money and other statements in the note get through.
- **It works without a model.** With no model, or no usable answer, built-in rules write the proposal and the page says so. Limit: the rules say the same thing each time.

![A proposed fix waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tuition-plan-reconciler/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Simulated processor] -->|signed webhook| W[Webhook intake]
  W --> L[(Ledger)] & S[(School records)]
  L & S & P --> R[Reconcile] --> M[Model or rules] --> H[Person approves] --> L
  H --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node.js, no web framework |
| Database | PGlite, running inside the process |
| Page | React 18, bundled with esbuild |
| AI | A model gateway set with `LLM_GATEWAY_URL`, optional |

## Run it

Needs Node 22.18 or later.

```bash
cd projects/tuition-plan-reconciler
npm ci
npm test
npm run eval
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Double charges:** with protections on, the processor gets one idempotency key per installment. A webhook's event id and its transaction are each recorded once, in the same database transaction as the money.
- **Status:** with protections on, an installment's status is computed from the ledger.
- **Forged webhooks:** the signature is an HMAC with a demo secret that is published in `src/engine.ts`, so it shows the method and protects nothing.
- **Checks:** `npm run eval` runs the six failures with protections on and off, then 200 random runs that repeat, renumber and shuffle events.
- **State:** one database in memory, shared by visitors and lost on restart.
- **Privacy:** what goes to a model is the problem, the student's invented name, the amount and which records have it.
- **Limits:** one charge per installment, so partial payments and a new charge after a refund are not handled.
- **Not included:** a real processor, bank or school system.
