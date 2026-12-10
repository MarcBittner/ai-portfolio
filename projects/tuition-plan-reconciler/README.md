# Charge tuition once, explain every cent

A student pays an installment on a tuition plan. The payment processor retries its webhook, a request times out, the student taps Pay twice. This demo breaks that path on purpose and checks that the card is charged once and the account is right. At the end of the day it reconciles the bank against the school's system and names the cause of every difference.

**Live demo:** https://tuition-plan-reconciler.demo.tanglement.ai (all data is made up; the processor, bank and school system are simulated)

![The demo after the first reconciliation item is explained](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on **Webhook retried**: three deliveries, one charge, one posting.
2. Untick **Protections on**. The account now shows three payments. Tick it again.
3. Try **Charge times out**, **Student clicks Pay twice** and **Refund arrives first**.
4. Scroll to the end of day. The bank and the school disagree; **unexplained** is $0.00.
5. Press **Explain** on a missing payment. A model writes it up and proposes a fix. Approve it and the row clears.
6. Press **Explain** on the entry with no payment behind it. The only fix on offer is to send it to a person.

## How it stays right

| Risk | What stops it |
|---|---|
| The same webhook arrives again | The event id is recorded in the same transaction that posts the money |
| The same payment arrives as a new event | One ledger entry per processor transaction |
| A charge request is retried, or Pay is tapped twice | The processor gets one idempotency key per installment and returns the first charge |
| Events arrive out of order | The installment status is computed from the ledger, never stored |
| A forged webhook | HMAC signature check |
| A payment amount with the wrong sign | The event type fixes the sign; anything else is refused |
| A model suggests the wrong fix | Code decides which action the records allow, and a person approves it |
| A model invents a figure | A note quoting any amount that is not on the record is replaced |

## Checks

`npm run eval` runs every failure with protections on and off, then 200 seeded random runs that repeat, renumber and shuffle the events. All must end with the right balance. The tests also confirm the random runs fail without the protections, so they can catch a regression.

## Run it

Needs Node 22.18 or later.

```bash
cd projects/tuition-plan-reconciler
npm install
npm run build
npm start        # http://localhost:8080
npm test
npm run eval
```

## Technical details

**Stack:** TypeScript on Node 22 (no web framework), React, PostgreSQL via [PGlite](https://pglite.dev/) running in the process, Docker.

- `src/engine.ts`: the simulated processor, webhook intake and the account view.
- `src/reconcile.ts`: compares processor, bank, ledger and school records, names each difference, and gates and applies fixes. The differences are summed separately from the totals, so a missed case shows up as a non-zero unexplained amount.
- `src/explain.ts`: asks a model for an action and a note, falls back to built-in rules, and the page says which one answered. Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint.
- `src/scenarios.ts`, `src/evaluate.ts`: the six failures and the random runs.
- `web/app.tsx`: the React page, bundled with esbuild.

Endpoints: `POST /webhooks/payments` (header `x-signature`: hex HMAC-SHA256 of the body, with the published demo secret in `src/engine.ts`), `GET /api/reconciliation`, `GET /health`.

Limits: the database is in memory and shared by all visitors. The school system posting happens in the same transaction as the ledger entry; against a real school system it would be an outbox with its own retries, which is the gap the reconciliation covers. The idempotency key allows one charge per installment; partial payments and a re-charge after a refund would need an attempt number in the key.
