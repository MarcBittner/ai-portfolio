# Multi-currency QR payment ledger

A traveller pays a local QR code abroad from a dollar wallet. This demo shows the part that has to stay correct as volume grows: the ledger underneath.

## Try it

Open the live page and press the five steps in order.

1. Pay a 250.00 THB QR. The exchange rate is locked and dollars are held.
2. Retry the same payment with the same key. The original payment comes back and nothing posts twice.
3. Send the provider's webhooks out of order and duplicated. Early events are parked, applied in sequence, and the duplicate is ignored.
4. Pay 30.00 BRL and fail it at the provider. The hold is released.
5. Reconcile against the provider's settlement file, clean and with planted errors. A changed amount and a payout the books never saw both show up as breaks with a suggested fix.

After every step the page shows that each currency still sums to zero.

## Technical details

- TypeScript on Node 20, no runtime dependencies. Integer minor units only; FX conversion uses half-even rounding.
- `src/ledger.ts`: append-only double-entry journal. A transaction must balance per currency, an idempotency key replays the original and rejects a changed body.
- `src/payments.ts`: FX lock and hold, then settle or release. Webhooks are de-duplicated by event id and applied by per-payment sequence number.
- `src/recon.ts`: matches settled payments against a provider file and classifies breaks.
- The journal is in memory so the demo resets cleanly; the same posting rules map to a Postgres table with a unique constraint on the idempotency key.
- `npm test` runs the Node test runner over the invariants above.
