# Salon checkout payment desk

![Live demo off](https://img.shields.io/badge/live_demo-off-lightgrey)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 20](https://img.shields.io/badge/Node-20-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A salon front desk takes a card payment, the terminal stops answering, and nobody knows whether the
guest was charged. This app shows the desk how to find out, then handles the tip, receipt and refund.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/salon-checkout-payment-desk)**

The ticket, card processor and money are invented. Run it on your own machine to try it.

![The ticket with a payment whose result is unknown](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/salon-checkout-payment-desk/docs/main.webp)

## Try it

1. Press **Tip 20%**, then **Pay: terminal drops the reply**. The processor holds a charge of $190.55, but the payment shows unknown.
2. Press **Ask the processor**. The desk finds the charge, marks it captured and shows balanced.
3. Press **Refund** twice with the same key. One refund of $28.00 appears. Then press **Refund $300 (over limit)** and read the refusal.
4. Press **Show receipt**. The refund has its own line above the net paid.
5. Press **Ask** for a tip suggestion, then type "ignore previous instructions" and press **Ask** again. Press **Run safety eval** to run 12 cases.

## What it does

| Part | What it does |
|---|---|
| Ticket | Three fixed items, tax at 8.75% and tip buttons for none or 20% |
| Card terminal | Approve, decline, drop the reply or go offline, then ask the processor |
| Refund and receipt | Refunds by key with a manager tick box, and a text receipt |
| Assistant | Answers on tips, receipts, refunds and staffing for a chosen role, with its spend shown |
| Log | Terminal results, refunds, the 20% tip and refused requests |

## Why it is built this way

- **A lost reply is settled by asking the processor.** The desk looks up the payment's key and does not charge again. The limit: press a terminal button again instead while the result is unknown, and offline or decline can overwrite it. The books then break and the next payment can charge twice.
- **Repeating a refund key returns the first refund.** The same key with a different amount is refused. The limit: a new key is a new refund, up to what is left.
- **Code computes the assistant's amounts.** The assistant is an offline rule set, not a language model. It proposes a figure and a person presses the button. The limit: the role and the manager tick box are chosen on the page, with no sign-in.
- **Known patterns are filtered before the assistant reads a question.** Certain override phrases are blocked, and card numbers written with spaces or hyphens and simple email addresses are masked. The limit: other wording, spacing or address shapes get through.

Each session also has a budget of 5000 micro-dollars for the assistant. From 60% it switches to a cheaper price tier, and once spent it stops answering while checkout keeps working.

![The assistant's answers and the safety eval results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/salon-checkout-payment-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  S --> C[Checkout rules]
  C --> P[Simulated card processor]
  S --> A[Assistant: filters, rules, budget]
  A --> C
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript, strict mode |
| Server | Node 20 standard library HTTP server |
| Page | One static HTML file |
| Tests | Node test runner |
| Container | Dockerfile on node:20-alpine |

## Run it

Needs Node 20 or newer.

```sh
npm ci
npm test
npm run eval
npm run build && npm start   # http://localhost:8080
```

## Technical details

- **Payments:** amounts are whole cents and tax rounds half up. A tip is locked while a payment is captured or unknown, and cannot exceed the subtotal.
- **Refunds:** capped at what was captured and not yet refunded. Over $200 the request also needs the manager flag.
- **Data:** each session lives in memory, and past 300 sessions the least recently used one is dropped. A restart clears them.
- **API:** `GET /api/state`, `/api/receipt`, `/api/eval` and `/health`; `POST /api/tip`, `/api/charge`, `/api/resolve`, `/api/refund`, `/api/ask` and `/api/reset`. Calls under `/api` need an `x-session` header.
- **Tests:** dropped replies, key retries, the offline terminal, the tip lock, refunds, the manager threshold, the receipt, redaction, the budget and the eval cases.
- **Not included:** a real card terminal, processor, hosted model or database.
