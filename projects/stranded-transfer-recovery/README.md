# stranded-transfer-recovery

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://stranded-transfer-recovery-demo.tanglement.dev

![main screen](docs/screenshot.png)

A payments team sends money abroad in steps: dollars become a digital dollar (USDC), a payout partner receives it, and the partner pays the recipient's bank. Sometimes the partner goes quiet in the middle, and nobody knows whether the bank was paid. Trying another partner at that moment can pay twice. This demo shows where the money is, refuses the unsafe moves, and finishes the transfer once the truth is known. All data is invented.

## Try it

1. Press **Reset sample data**. Transfer **TR-1001** for $250,000.00 is selected, marked **outcome unknown**, and the money sits at **Payout partner A**. Press **Send through partner B**. It is refused: paying through B now could pay the bank twice.
2. Press **Ask partner A what happened**. Partner A answers that it rejected the payout. The transfer is now **rejected** and the money is still held at partner A.
3. Press **Send through partner B**. The USDC comes back from A, goes to B, and the bank is paid. The screen reads **Bank payments in the partners' records: 1**.
4. Under **New transfer**, leave **What partner A does** on **Our worker crashes right after the partner accepts** and press **Send transfer**. The new transfer reads **worker stopped**: the request went out and no answer was written down.
5. Press **Restart worker**. Finished steps show as **replayed** and are not run again. The payout request is repeated with the same key, so partner A has received 2 requests and paid the bank once.

## Why it is built this way

- A timeout is its own state, not a failure. Only the partner's final answer allows another route or a refund.
- Each step records its result and its ledger posting in one database transaction. A restarted worker reads that history and continues, without moving money twice.
- Every partner request has a key made from the transfer and the partner. A repeated request gets the first answer back.
- "Not found" from a partner proves nothing, because the request may still be on its way. The only safe moves are to ask again or resend with the same key.

## Technical details

- TypeScript on Node.js 22, Fastify, SQLite through `node:sqlite`. One plain TypeScript page, no UI framework.
- `src/desk.ts` is the workflow and operator decisions, a small version of durable execution as Temporal does it. `src/rules.ts` says which move is safe. `src/partners.ts` simulates the two payout partners.
- API: `GET /api/transfers`, `GET /api/transfers/:id`, `POST /api/transfers` (needs an `Idempotency-Key` header), `POST /api/transfers/:id/actions`, `POST /api/reset`, `GET /health`. A partner timeout answers 424, an unsafe move 409, bad input 422.
- Tests cover the unsafe moves after a timeout, both answers from the partner, a lost request, a double click, a refund, a restarted worker on a reopened database, a reused idempotency key and the append-only ledger.
- Not included: real banks, chains, partners or Temporal, currency conversion and fees, partner webhooks, sign-in. The sanctions check is simulated. Data is shared by visitors and reset on restart.

```sh
docker build -t stranded-transfer-recovery . && docker run -p 8080:8080 stranded-transfer-recovery
```
