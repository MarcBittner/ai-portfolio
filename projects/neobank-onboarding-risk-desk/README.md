# Neobank onboarding and risk desk

A small money app and the back-office behind it, in one repo. A customer applies, gets checked, opens an account, sends money across currencies and earns rewards. A risk analyst works the cases the rules could not decide, and a support desk answers tickets from the real ledger.

## Try it (about 3 minutes)

1. **Customer tab:** pick "Clean applicant" and submit. The score and the reasons are shown, and an account opens.
2. **Wallet tab:** send 100 USD to MYR. The quote shows the rate and the 0.6% spread before you confirm. Press Send a second time without changing anything: the same payment comes back and nothing is charged twice.
3. Change the amount to 3,000. The payment is held by the risk rules and appears in the **Ops tab** queue. Approve it there and the ledger settles.
4. **Ops tab:** file the "charged twice" ticket. The answer is built from the ledger, not from a canned reply. Try "my card was stolen" for the urgent path.
5. Back on the Customer tab, submit the expired-passport applicant: no account yet, it waits in the review queue until an analyst approves.

## What it shows

- **Onboarding that explains itself.** Every decision lists the rule that caused it. Hard rejects (sanctioned country, under 18) are separate from scored review signals.
- **Money handled as whole minor units.** No floating-point balances. Retried requests are safe through an idempotency key.
- **Risk hold with a human step.** Large or over-limit payments are held and only settle on approval; a rejected hold leaves the balance untouched.
- **Rewards and FX in the same flow.** Points are 1 per $10, 2x on FX and 3x on travel.
- **One audit trail** across the customer, risk, ledger and support actions.

## Run it

```bash
npm install
npm test
npm run build && npm start    # http://localhost:8080
```

## Technical details

- **Stack:** TypeScript on Node 22 (plain `node:http`, no server framework); React 18 built with Vite. One container, `GET /health`, listens on `$PORT`.
- **API:** `POST /api/onboard`, `POST /api/quote`, `POST /api/payments` (requires `Idempotency-Key`), `POST /api/cases/:id/approve|reject`, `POST /api/support`, `GET /api/state`, `POST /api/reset`.
- **State:** in memory, one desk per browser session (`x-session`), cleared on restart. In production the ledger would be a database with the same checks inside a transaction.
- **Rules:** `kyc.ts` (scored assessment, hard rejects), `ledger.ts` (FX quote, points, tiers), `support.ts` (ticket triage). Rates are fixed sample values, not a market feed, and the KYC lists are illustrative.
- **Tests:** `test/core.test.ts` covers each sample decision, idempotent replay, overdraft refusal, hold then approve and reject, review-gated account opening, rewards multipliers and the ledger-backed support answer.
