# Change orders against the bid

**Live demo: https://change-order-bid-reconciler.demo.tanglement.ai**

On a construction job, extra work often gets built before anyone writes the change order. If it is never written and approved, the builder does not get paid for it.

This app takes a superintendent's note, turns it into a change order priced at the bid rate, and shows which bid lines have more installed than the bid and approved changes allow.

## Try it (about two minutes)

1. Look at the table. Drywall is 58 sheets over the bid, and nothing authorizes it.
2. Keep the **Drywall overrun** note selected and press **Read note**. It becomes +58 sheets, priced.
3. Press **Log as change order**. The line changes to *Awaiting approval*.
4. Press **Approve**. The money moves from unauthorized to approved.
5. Try **No quantity** and **Wrong unit**. The app refuses to price them and says what is missing.
6. **Reset sample job** puts everything back.

All data is synthetic.

## Why it is built this way

- A language model reads the note, because field notes are free text. It only proposes a bid line and a quantity.
- Code checks that proposal: the cost code must be on the bid, the quantity must be written in the note, and the unit must match. All pricing is arithmetic in code.
- If the model is down or fails the check, a rules reader takes over, and the screen says which one answered and why.
- A person approves every change order. A rejection needs a reason.

## Technical details

Next.js (App Router), TypeScript, Prisma, Postgres.

| Path | What it holds |
| --- | --- |
| `lib/reader.ts` | Reads a note (model, then rules) and checks the result |
| `lib/reconcile.ts` | Bid, approved, pending and installed quantities per line |
| `prisma/schema.prisma` | `BidLine` and `ChangeOrder` |
| `app/api/` | State, read, log, approve or reject, reset, health |
| `tests/` | Reader and reconciliation tests |

Run it:

```sh
docker build -t change-orders .
docker run -p 8080:8080 change-orders
```

The image runs its own Postgres with disposable sample data. Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to use a model; without it the rules reader answers.

Local development needs `DATABASE_URL` pointing at a Postgres database with `prisma/migrations/0001_init/migration.sql` applied:

```sh
npm ci && npx prisma generate && npm run dev
```

Limits: one sample job, six bid lines, no sign-in, and installed quantities are seeded rather than entered.
