# retry-safe-invoice-node

[![Live demo](https://img.shields.io/badge/live-demo-brightgreen)](https://retry-safe-invoice-node-demo.tanglement.dev)
[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-blue)
![Vue](https://img.shields.io/badge/Vue-green)

**Live demo: [retry-safe-invoice-node-demo.tanglement.dev](https://retry-safe-invoice-node-demo.tanglement.dev)**

![main screen: the workflow as built bills two orders twice and misses two](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/retry-safe-invoice-node/docs/screenshot.png)

A company automates "when an order is paid, create the invoice". The demo goes well. In production the accounting system (the ERP) answers late and the shop sends the same message twice. Some customers are billed twice and others get no invoice. This demo is for the engineer who has to hand that workflow over. It shows the failures, fixes them in a custom workflow step, and sorts the lessons into notes for the product team. All orders, customers and the ERP are invented.

## Try it

1. Press **Run the day as built**. A red banner reads "Not safe to hand over: $2,140 billed twice, $2,775 never invoiced." Open **Execution log** under SO-1002 to see the retry that created the second invoice.
2. Press **Run the day with the fixes**. Five orders are invoiced once. SO-1005 waits under **Error queue** because its customer has no tax ID.
3. Type `US-47-2210` into **Customer tax ID** and press **Replay**. The banner turns green: "Ready to hand over: 6 orders, 6 invoices."
4. Press **Write the product note**. Each problem is filed as a one-off fix, a reusable node improvement or a product feature. The line above the note says whether a model or the template wrote it.
5. Set **Idempotency key** to **Customer + amount** and press **Run these settings**. SO-1006, a real second order, is now "Never invoiced".

![the hard part: after a timeout the node looks the order up, and the replayed order is created once](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/retry-safe-invoice-node/docs/detail.png)

## What it does

| Control | What happens |
|---|---|
| **Run the day as built** | Sends the sample webhooks through the node with its default settings |
| **Run the day with the fixes** | Sends them again with a key, a lookup, a wait and an error queue |
| **Execution log** | Shows each try for one order and what the ERP answered |
| **Replay** | Sends one parked order through the node again |
| **Write the product note** | Writes the note for the product team, once a run no longer double-bills or loses orders |
| **Run these settings** | Runs the day with your own choice of the four settings |

## Why it is built this way

- **The node claims the order ID before it calls the ERP.** Two copies of one message can run at the same moment, so "check, then create" is not enough. Limit: claims live in memory here. A real deployment needs a unique insert in a database.
- **After a timeout or a server error, the node looks the order up before it creates.** Such an answer does not say whether the invoice was written, and this ERP cannot reject a repeat by itself. Limit: an ERP that writes the invoice after the lookup has answered can still end up with two.
- **A claim with an unknown outcome is reopened only for a lookup.** A replay with the lookup setting looks first and can then finish the order. With the retry setting it is skipped. Limit: a process that crashes between claim and create leaves the claim held.
- **The banner is judged from the ledger.** An execution that ends without an error can still bill twice, so shop orders are compared with ERP invoices. Limit: it checks invoice counts, not amounts.

## Architecture

```mermaid
flowchart LR
  P[Screen] -->|run, replay, note| S[HTTP server]
  S --> R[One day of webhooks]
  R --> N[Custom node]
  N -->|create and look up over HTTP| E[Stand-in ERP]
  N --> C[(Claims in memory)]
  R --> Q[(Error queue)]
  S -->|optional| M[Language model]
```

## Stack

| Layer | Choice |
|---|---|
| Server and node | TypeScript on Node 22 |
| Screen | Vue, built with Vite |
| Tests | Vitest |
| Container | Docker |

## Run it

```bash
docker build -t retry-safe-invoice-node . && docker run -p 8080:8080 retry-safe-invoice-node
```

Without Docker:

```bash
npm ci
npm test
npm run build
npm start
```

## Technical details

- `src/node.ts` is the custom node. It declares its settings and works through the context handed to it (`src/contract.ts`). The screen builds its setting lists from that declaration.
- `src/erp.ts` is a stand-in ERP on a local port. The node calls it over real HTTP with a real timeout, and it answers 429 with `Retry-After`.
- "As built" is the same node with its default settings: three tries back to back, no key, no error queue.
- `LLM_GATEWAY_URL` is the base address of an OpenAI-compatible endpoint for the product note. The request carries no API key and no model name. Code checks that each finding is present and filed under the right class, with no other order ID and no figure written in digits. It does not judge the wording of the reasons. Without a model, or when the draft fails the check, a template is used.
- The four findings are written for this sample day, not detected from logs.
- Tests cover the settings, server errors and failed lookups, replay, the note check and the API refusals.
- Not included: sign-in, a durable claim store (claims and the queue live in memory), stored credentials, and packaging for a specific workflow product.
