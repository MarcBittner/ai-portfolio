# Roof Quote to ERP

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://roof-quote-to-erp-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![LWC](https://img.shields.io/badge/LWC-00A1E0)](https://lwc.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A maker of roofing systems quotes in a sales system (CRM) and ships from a stock and finance
system (ERP). A roof can be quoted that gets no warranty, one order can be shipped twice, and
code from a partner can fail when many records arrive at once. This app shows each problem and
what stops it.

**Live demo: [roof-quote-to-erp-demo.tanglement.dev](https://roof-quote-to-erp-demo.tanglement.dev)**

The accounts, prices, rules and partner code are invented.

![The quote screen with materials and the price waterfall](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/roof-quote-to-erp/docs/main.webp)

## Try it

1. On **Quote**, set **Warranty** to **30 years**. The quote is blocked, because the membrane is too thin.
2. Set **Membrane** to **TPO 80 mil**. The materials and the price return. Tick **Approvals received** and press **Turn quote into order**.
3. On **Send to ERP**, choose **ERP saves the order, the reply is lost**, clear **ERP checks the order key before creating**, and press **Send order**. **Run reconciliation** reports two sales orders for one key.
4. Press **Clear all orders**, tick the box again, press **Send order** and **Run reconciliation**. Both systems agree.
5. On **Review partner code**, press **Review code**. The partner's handler goes back with 6 findings, 4 of them blocking. **Load reworked handler** and review again: no rule fires.

## Screens

| Screen | What it does |
|---|---|
| Quote | Checks the roof against product rules, lists materials, and shows each discount and the approvals it needs |
| Send to ERP | Sends the order with a fault you choose, logs each attempt, and compares both systems |
| Review partner code | Checks a pasted Apex class or trigger and names line, reason and fix |

## Why it is built this way

- **A retry after a lost reply books once.** The order carries one key, and the ERP returns the order it already holds for that key. The key belongs to one press of **Send order**. Press it twice for one quote and you get two keys and two orders, and reconciliation sees nothing wrong.
- **An unknown part goes to a person.** The order waits instead of being retried, since a retry gets the same answer. **Map part and resend** then uses the same key. In this demo it is the first part that is unknown.
- **Code review reads the parsed code, not the text.** A query named in a comment is not flagged. A query in a for-each header runs once and is allowed, unless that loop sits inside another. One gap: a query in the condition of a `while` or a counting `for` runs on each pass, and the review misses it when no other loop is around it. The review also does not follow calls: a query inside a helper method that a loop calls is missed.
- **A roof that breaks a rule gets no price.** A 30 year warranty needs a thick membrane, and one membrane type is sold only glued down. Two rules and two range checks are the whole list. Approval is a box that anyone can tick.

![A lost reply that booked one order twice, found by reconciliation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/roof-quote-to-erp/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Q[Quote rules and price] --> O[Order with one key]
  O --> E[Simulated ERP with faults]
  E --> R[Reconciliation]
  O --> R
  B[Browser: Lightning Web Components] --> Q
  B -->|pasted Apex| S[Node server]
  S --> A[Apex parser and rules] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | JavaScript, Lightning web components (`lwc`), built with Rollup |
| Server | Node 22 with its built-in HTTP server |
| Code review | `@apexdevtools/apex-parser` |
| Data | Price rules in `src/lib/pricing.js`, no database |
| Tests | The Node test runner |

## Run it

Needs Node 22.

```bash
cd projects/roof-quote-to-erp
npm install
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **What runs where:** pricing, the ERP and the retries run in the browser. Only the code review uses the server, which parses the text and does not run or store it.
- **Price:** account, volume and rep discounts come off in that order. Over 15% in total needs a sales manager, over 22% also finance.
- **Apex files:** `force-app` holds a reworked order handler, its trigger, the discount calculation and a test class. The tests parse them. They have not been run in a real org, and the custom fields and the event they use are not included.
- **Limits:** a class marked "without sharing" passes the sharing rule. Calls to other systems are found only by a few usual variable names. Files over 20,000 characters are refused.
- **Data:** orders are lost on reload.
- **Tests:** cover pricing, the lost reply, the unknown part, the review findings and Apex syntax.
- **Not included:** a real CRM or ERP connection, sign-in, or saved quotes.
