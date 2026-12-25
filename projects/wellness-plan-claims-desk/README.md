# Deciding what a pet wellness plan pays on a vet invoice

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wellness-plan-claims-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Pet owners pay monthly for a plan that covers exams, vaccines and tests. Clinic invoices use
their own wording, such as "4DX snap", so someone has to match each line to a benefit. This app
matches the lines, works out what the plan and the owner pay, and lets staff approve.

**Live demo: [wellness-plan-claims-desk.demo.tanglement.ai](https://wellness-plan-claims-desk.demo.tanglement.ai)**

All pets, plans and prices are invented.

![A cat invoice with four lines priced and two held for staff](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wellness-plan-claims-desk/docs/main.webp)

## Try it

1. Choose "Cat annual with messy invoice text" and press **Run claim**. Rules match four lines and two are held for staff.
2. Press **Ask the model to map the held lines**. A proposal shows which model tier answered. A small model is often wrong.
3. Pick a code for each held line, then press **Approve and post**. Press it again: the app reports the claim as already posted.
4. Choose "Payment late, limit already used" and press **Run claim**. The second rabies vaccine gets only the plan discount.
5. Choose "Plan paused for non-payment" and press **Run claim**: the owner pays list price. Then press **Check gate** beside v2-any-keyword to see it blocked.

## What it does

| Part | What it does |
|---|---|
| Invoice | Offers four sample visits and shows the pet's benefits and use |
| Adjudication | Shows what **Run claim** or the model button computed for each line: code, plan payment, discount, owner payment and reason |
| Approve and post | Records the claim and counts the benefits used |
| Evaluation | Scores three versions of the matching rules on 34 labelled lines |

## How the AI is kept honest

- **The model proposes a code and code does the money.** Amounts, limits, grace and discounts are computed in whole cents. Limit: the proposed code does decide which benefit the preview prices.
- **The model is asked only about lines the rules could not match.** The first catalog code in its answer is read. It is rejected if there is none, or if the rules found several matches and it is not one of them. Limit: otherwise a sentence that merely mentions a code counts as that code.
- **A code that differs from the rules needs staff confirmation to post.** The server refuses it otherwise. Limit: there is no sign-in, so the confirmation is whatever the page sends.
- **Posting the same claim twice spends once.** The claim is identified by the member, the lines and their codes. Limit: post again with a different code and it counts as a new claim.
- **A rule version must pass a gate.** It must grant no coverage in error, hold at most 30% of lines and match at least as many as the current one. Limit: that is measured on the 34 labelled lines only.

![The evaluation table with one version blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wellness-plan-claims-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  I[Invoice lines] --> R[Phrase rules]
  R -->|unmatched| M[Model proposal]
  R --> A[Price in cents]
  M --> A
  A --> S[Staff approve] --> L[(Ledger in memory)]
  E[Labelled lines] --> G[Gate]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node.js, its built-in web server |
| Page | HTML and a script with no build step |
| AI | A shared model gateway, set with `LLM_GATEWAY_URL` |
| Tests | Node's test runner |

## Run it

Needs Node 20, the version in the Dockerfile. The test script does not run on Node 22.

```bash
cd projects/wellness-plan-claims-desk
npm ci
npm test
npm run eval
npm start   # http://localhost:8080
```

Without `LLM_GATEWAY_URL` the model button is off and the rest works.

## Technical details

- **Grace:** a late payment keeps coverage for 10 days. After that the owner pays list price.
- **Privacy:** an unmatched line's text is sent to the model gateway. All text in the demo is sample text.
- **State:** each page load has its own ledger in memory, so a reload starts fresh. It is also dropped after 30 idle minutes, on restart, on **Reset ledger**, or when too many sessions are open.
- **Code:** `src/classify.ts` holds the phrase rules, `adjudicate.ts` the money, `ledger.ts` posting, `llm.ts` the model call and `eval.ts` the gate.
- **Tests:** they cover totals that add up, benefit limits, posting twice, the gate and the server.
- **Not included:** typing your own invoice, a database, sign-in and payment to clinics.
