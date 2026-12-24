# Stranded transfer recovery

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stranded-transfer-recovery-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)](https://fastify.dev/)

A payments team sends money abroad in steps. Dollars become a digital dollar (USDC), a payout
partner receives it, and the partner pays the recipient's bank. Sometimes the partner goes quiet
in the middle, and the team does not know if the bank was paid. Trying another partner at that
moment can pay twice. This demo shows where the money is, refuses the unsafe moves, and finishes
the transfer once the partner has answered.

**Live demo: [stranded-transfer-recovery-demo.tanglement.dev](https://stranded-transfer-recovery-demo.tanglement.dev)**

All data is invented. The partners, the chain and the sanctions check are simulated.

![A payout that timed out, with the moves an operator can try](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stranded-transfer-recovery/docs/screenshot.png)

## Try it

1. Open the page. Transfer **TR-1001** is **outcome unknown**, and its $250,000.00 sits at **Payout partner A**. Press **Send through partner B**. It is refused, because the bank could be paid twice.
2. Press "Ask partner A what happened". Partner A answers that it rejected the payout. The bank was not paid, and the money is still at partner A.
3. Press **Send through partner B**. The USDC comes back from A, goes to B, and the bank is paid. The screen reads "Bank payments in the partners' records: 1".
4. Under **New transfer**, leave **What goes wrong** on **Our worker crashes after A accepts** and press **Send transfer**. The new transfer is marked **worker stopped**: the request went out and no answer was written down.
5. Press **Restart worker**. The worker skips 4 finished steps and repeats the payout request with the same key. Partner A has received 2 requests and paid the bank once.

![After the restart: two requests, one bank payment](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stranded-transfer-recovery/docs/detail.png)

## What it does

| Part | What it does |
|---|---|
| Where the money is, by our ledger | Adds up the ledger lines of one transfer, account by account |
| Ask partner A what happened | Reads the partner's record and changes nothing at the partner |
| Resend to partner A, same key | Repeats the payout request. A partner that already has it sends its first answer again |
| Workflow history | Lists steps, timeouts, refusals and decisions in order |
| New transfer | Starts a transfer with the problem you choose |

## Why it is built this way

- **A timeout is its own state, not a failure.** Another route or a refund opens only after the partner's final answer. The limit: if a partner stays silent, the transfer waits. There is no deadline and no escalation.
- **A step's result, its ledger line and the new status are saved in one database transaction.** A restarted worker reads the history and goes on from there. The limit: a crash halfway through a refund is not covered.
- **Each payout request has a key made from the transfer and the partner.** A repeated request gets the first answer back. The limit: this needs a partner that honours keys, as the simulated ones do.
- **"No record" from a partner is not proof.** The request may still be on its way. So the desk offers a resend with the same key, and still refuses the other partner and the refund.

## Architecture

```mermaid
flowchart LR
  O[Operator page] --> S[server.ts]
  S --> R{rules.ts: is this move safe?}
  R -->|no| X[Refused, with the reason]
  R -->|yes| D[desk.ts: workflow]
  D -->|request with a key| P[partners.ts: partners A and B]
  P -->|paid, rejected or no answer| D
  D --> H[(History and ledger)]
  H -->|read again after a crash| D
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, Fastify |
| Data | SQLite through `node:sqlite` |
| Page | HTML, CSS and TypeScript, no framework |
| Tests | `node:test` |

## Run it

Needs Node.js 22.13 or newer.

```bash
npm ci
npm run build
npm test
npm start   # http://localhost:8080
```

Or in a container:

```bash
docker build -t stranded-transfer-recovery .
docker run -p 8080:8080 stranded-transfer-recovery
```

## Technical details

- **Workflow:** `src/desk.ts` is a small version of durable execution, the idea behind Temporal. It does not use Temporal. The crash is simulated inside the server. A test closes the database file, opens it again and finishes the transfer.
- **API:** `GET /api/transfers`, `GET /api/transfers/:id`, `POST /api/transfers` with an `Idempotency-Key` header, `POST /api/transfers/:id/actions`, `POST /api/reset` and `GET /health`. A partner timeout answers 424, an unsafe move 409 and bad input 422.
- **Visitors:** the page gives each visit its own sample data, kept in memory. The server keeps the 100 most recent visits, and a restart clears them. API calls without an `X-Visit` header share one desk.
- **Tests:** unsafe moves after a timeout, both partner answers, a lost request, a double click, a refund, a restarted worker, a failed save, a reused key, separate visitors and wrong input.
- **Not included:** real banks, chains or partners, currency conversion and fees, partner webhooks, alerts and sign-in.
