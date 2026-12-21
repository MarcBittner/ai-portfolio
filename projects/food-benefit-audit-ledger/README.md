# Food-is-medicine benefit authorization ledger

A small, working model of the part of a food-as-medicine benefit that has to be right: a dietitian authorizes medically tailored meals for a member, a meal vendor fulfils them, and an auditor can later see exactly what was approved, ordered and delivered.

## Try it (about 3 minutes)

Open the live page and follow the numbered steps on the left.

1. Request 21 meals, then send the identical request again. The second call returns the first authorization instead of creating another.
2. Process the queue message that hands the order to the vendor.
3. Have the vendor report a delivery, then report it again with the same shipment id. Only one delivery is recorded.
4. Process a delivery but "crash" before acknowledging. Advance the clock 31 seconds and process again: the message returns, is recognised as already applied, and adds no second ledger entry.
5. Edit an approved quantity in the ledger. The chain check names the first event that no longer matches.
6. Open the audit packet: authorization, every event, chain status, and no member name.

## Why it is built this way

- **Idempotency keys** on the create call, so web and mobile clients can retry safely.
- **At-least-once queue** with a visibility timeout, a receive limit and a dead-letter queue, the same behaviour as SQS. Consumers are idempotent, so a duplicate or a redelivery does nothing twice.
- **Hash-chained ledger.** Each event stores the hash of the one before it. Changing any past event breaks every later link.
- **Privacy first.** The member name is turned into a one-way token on arrival and never stored.
- **Reconciliation.** Approved, delivered and ledger totals are compared per authorization.

## Technical details

- TypeScript on Node 22 with no runtime dependencies (types are stripped at run time); the page is plain browser script served from `src/ui.ts`.
- State is in memory and shared by all visitors; "Reset demo" clears it.
- `GET /health`, `GET /api/state`, `POST /api/authorizations` (needs `Idempotency-Key`), `POST /api/queue/process`, `POST /api/vendor/deliveries`, `GET /api/authorizations/:id/audit-packet`.
- Run: `npm start` (PORT, default 8080). Tests: `npm test`. Typecheck: `npm run typecheck`.
- Demo data only. No real member or health information.
