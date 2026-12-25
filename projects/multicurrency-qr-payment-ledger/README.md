# A payment ledger for QR codes paid abroad

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multicurrency-qr-payment-ledger.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A traveller scans a shop's QR code abroad and pays from a wallet held in dollars. Networks
drop, the payment provider's messages arrive late or twice, and the books still have to add
up. This demo shows the ledger underneath that payment.

**Live demo: [multicurrency-qr-payment-ledger.demo.tanglement.ai](https://multicurrency-qr-payment-ledger.demo.tanglement.ai)**

The wallet, shops, rates and provider are invented. No money moves.

![The ledger after a payment: the event log, balances and journal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicurrency-qr-payment-ledger/docs/main.webp)

## Try it

Everyone shares one ledger, so press **Reset** first.

1. Press **Pay 250.00 THB**. The log shows a hold of 715 US cents at a locked rate.
2. Press **Retry same payment**. The log says the original payment came back and nothing posted twice.
3. Press **Send settled first, then authorized, then settled again**. The early message is parked, applied after the one before it, and the repeat is ignored.
4. Press **Pay 30.00 BRL then fail it**. The hold is released.
5. Press **Reconcile (file with errors)**. The differences show up, each with a suggested fix.

## What it does

| Part | What it does |
|---|---|
| Try it | The buttons above, plus a clean reconciliation that should match |
| What happened | A numbered log that the engine writes as it works |
| Balances (minor units) | Each account and currency that is not zero, and whether each currency sums to zero |
| Reconciliation | Compares settled payments with a made-up provider file by payment id and amount |
| Journal (append-only) | Each posted transaction with its key and its lines |

## Why it is built this way

- **A transaction has to balance.** Before posting, the ledger adds up the lines of each currency and checks each sum against zero and each amount for a whole number. It does not judge the amount itself: the API accepts a negative payment.
- **A retry returns the first payment.** Sending the key of a held payment again with the same amount and shop posts nothing new, and a different amount or shop is refused. The currency is not compared.
- **Provider messages wait their turn.** A message that is not the next number for its payment is parked, and an event id already taken for a known payment is ignored. The payment's state is not checked, so a payment that failed can still be settled by a later message.
- **Posted entries are not corrected in place.** The app's code only adds to the journal, and reconciliation suggests a fix without posting it. **Reset** throws the whole journal away.

![Reconciliation showing two differences and their suggested fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicurrency-qr-payment-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> E[Payment engine]
  E --> F[Fixed exchange rates]
  E --> L[(Ledger in memory)]
  S --> R[Reconciliation]
  R --> E
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node, `node:http`, no runtime dependencies |
| Page | One static HTML file with its own script |
| Storage | In memory |
| Tests | Node's built-in test runner |

## Run it

Needs Node. The container image uses Node 20.

```bash
cd projects/multicurrency-qr-payment-ledger
npm ci
npm test
npm start   # http://localhost:8080
```

`npm test` builds the code first, so run it before `npm start`.

## Technical details

- **Exchange rates:** fixed mid rates for THB, BRL and VND, less a spread of 0.6 percent. The dollar amount is rounded to whole cents. The page uses THB and BRL.
- **Accounts:** a seeded top-up gives the one wallet 500.00 US dollars.
- **Reconciliation:** finds a changed amount, a provider row with no settled payment, and a settled payment with no provider row.
- **Data:** nothing is stored on disk. A restart or **Reset** starts again from the top-up.
- **Tests:** balance and key rules, rounding, retries, message order, the sums after a failure, reconciliation and the balance limit.
- **Not included:** a database, sign-in, a real payment provider and live rates.
