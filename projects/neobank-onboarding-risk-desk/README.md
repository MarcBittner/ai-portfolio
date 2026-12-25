# Sign-up checks, payments and a risk queue for a money app

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://neobank-onboarding-risk-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

A money app has to decide who may open an account and which payments need a second look.
This demo shows both sides: the customer who signs up and sends money, and the staff member
who decides the cases the rules could not.

**Live demo: [neobank-onboarding-risk-desk.demo.tanglement.ai](https://neobank-onboarding-risk-desk.demo.tanglement.ai)**

The people, accounts, rates and watch lists are invented. No money moves.

![The wallet with a payment quote and the payment list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/neobank-onboarding-risk-desk/docs/main.webp)

## Try it

1. On **Customer onboarding**, the clean applicant is filled in. Press **Submit application**. You see the decision, the score, the reason and a new account.
2. Open **Wallet and payments** and press **Send**, then **Send** again without changing anything. The same payment comes back and nothing is charged twice.
3. Change **Amount** to 3000 and press **Send**. The payment is held.
4. Open **Ops and risk** and press **Approve** on that case. Then press **File ticket** for the "charged twice" message already typed there. The answer comes from your payment list.
5. Back on **Customer onboarding**, press **Expired passport, high volume (manual review)** and **Submit application**. No new account opens until a case is approved.

## What it does

| Tab | What it does |
|---|---|
| Customer onboarding | Sample or typed applications, with the decision and its reasons |
| Wallet and payments | Balances, a quote before sending, and the list of payments |
| Ops and risk | The review queue, support tickets and the audit log |

## Why it is built this way

- **A sign-up decision comes with reasons.** A sanctioned country or an age under 18 is rejected outright. Other signals add to a score: 30 or more goes to review and 70 or more is rejected. Age is worked out from the birth year and a fixed date.
- **A large payment waits for a person.** If the balance covers a payment but it converts to more than 2,000 US dollars in whole cents, or would take the settled total above 5,000, it is held and the balance does not move until approval. The total is not reset by day, and approval does not check the limit again.
- **The same payment key does not charge twice.** A repeat of a held or settled payment returns it. It does so even if the repeat asks for something else, so the page makes a new key when you change a field.
- **Balances are whole cents.** Amounts are stored as integers and the received amount is rounded down. The exchange rates themselves are decimal numbers.

![The review queue with a decided case, a support ticket and the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/neobank-onboarding-risk-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node server]
  S --> D[Desk per session id]
  D --> K[Sign-up rules]
  D --> L[Quotes and ledger]
  D --> T[Ticket triage]
  D --> Q[Review queue and audit log]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, `node:http`, no server framework |
| Page | React 18, built with Vite |
| Storage | In memory |
| Tests | Node's built-in test runner |

## Run it

The package asks for Node 22 or later.

```bash
cd projects/neobank-onboarding-risk-desk
npm install
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Money:** a new account starts with 10,000 US dollars. Currencies are USD, EUR, MYR, SGD and THB, at fixed sample rates with a 0.6 percent spread between different currencies.
- **Rewards:** 1 point for each full 10 dollars of the converted amount, times 2 for the fx category and times 3 for travel. The sender picks the category.
- **Support:** tickets are sorted by keywords. The duplicate-charge answer reads the settled payments, and the identity-check answer depends on whether a sign-up case is open. The other answers are fixed text. The fraud answer says a card was frozen, but the demo has no card and freezes nothing.
- **Sessions:** the page makes a session id and the server keeps a desk for it. The server keeps 200 of them, and a restart clears them.
- **API:** `POST /api/onboard`, `/api/quote`, `/api/payments` with an `Idempotency-Key` header, `/api/support`, `/api/reset` and `/api/cases/<id>/approve` or `/reject`, plus `GET /api/state` and `/api/samples`.
- **Tests:** they include the sample decisions, the age rule, repeats, too little balance, hold then approve or reject, points, the duplicate-charge answer and the fraud priority.
- **Not included:** sign-in, a database, document scanning and real payments.
