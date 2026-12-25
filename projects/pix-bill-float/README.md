# Pay a supplier bill by Pix, repay within 10 days

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pix-bill-float.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A small business in Brazil has a supplier to pay today, and the sales that cover it arrive
over the next week. This demo pays the bill by Pix, an instant bank transfer, and collects
later, showing why a request is approved or refused. No real money moves.

**Live demo: [pix-bill-float.demo.tanglement.ai](https://pix-bill-float.demo.tanglement.ai)**

All businesses, codes and money are invented.

![An approved bill with its checks and the cash chart](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pix-bill-float/docs/main.webp)

## Try it

1. Padaria Aurora is chosen. Press **Check the bill**: you see the decision, three checks, the fee and a 14 day cash chart.
2. Press **Pay with one tap**, then **Tap again (simulate a double tap)**. There is still one payment.
3. Press **+7 days**, then **Repay by Pix**. The bank notice is sent twice, the money moves once and the limit goes up.
4. Press **Start over**, set **Repay in** to 4 days, press **Check the bill**, **Pay with one tap** and **+7 days**. The payment is overdue and new credit pauses.
5. Press **Studio Lia**, then **Check the bill**: it is refused. Change one character of the code and check again: the code is rejected.

## What it does

- **Choose a business:** three businesses, with cash, limit, available credit and the day.
- **Paste the bill's Pix code:** reads the payee and amount from a Pix code.
- **Instant decision:** the checks and the cash chart, with and without credit, and the fee when approved.
- **Repay, or miss the date:** move days forward, repay, and read the events and ledger.

## Why it is built this way

- **Rules decide, a model rewords.** Three checks approve or refuse. The model is sent the text with amounts hidden behind tags, and its answer is dropped if a tag is lost or a new number appears in digits. Its meaning is not checked.
- **A second tap sends no second payment.** A repeat with the same request key returns the first one, and the same business cannot pay one bill twice.
- **A repeated bank notice moves money once.** A notice that has already repaid a loan is ignored, and a repaid loan cannot be repaid again.
- **Money is whole centavos in a double entry ledger.** An entry that does not sum to zero is rejected.
- **A damaged code is refused.** A check value at the end of the code must match its contents. It catches mistakes, not a forger who works it out again.

![A payment gone overdue with its reminders](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pix-bill-float/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> S[node:http server]
  S --> C[Pix code reader]
  S --> R[Credit rules]
  S --> L[(Loans and ledger in memory)]
  S -->|on request| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Web | Plain HTML and JavaScript with an SVG chart |
| Server | TypeScript on Node, `node:http`, no runtime package |
| Data | In memory |
| Tests | The Node test runner |

## Run it

Needs Node 22.

```bash
npm ci
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Checks:** nothing overdue, the bill fits the available limit, and the amount due with fee, plus other open amounts, fits within 80% of expected Pix sales in the term.
- **Terms:** 1 to 10 days, with a fee of 0.3% a day rounded up. The limit and fee formulas are made up.
- **Model:** `LLM_GATEWAY_URL` points at a chat completions gateway. Without it, **Explain in plain words** shows the rules text.
- **Sessions:** kept per visitor id and business, at most 500, and lost on restart. There is no sign-in.
- **Tests** cover codes, decisions, repeated taps and notices, the ledger, a model answer that changes a number and the HTTP path.
- **Not included:** real Pix or bank links, signature checks on bank notices and a database.
