# Wallet ledger: money is the source of truth

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
![Node 22](https://img.shields.io/badge/node-22-339933)
![SQLite](https://img.shields.io/badge/db-SQLite-003B57)

When an app holds people's money, the balance cannot be a number someone edits. It has to be the sum of entries that were written together or not at all. This demo is a small Node.js wallet ledger that shows how that stays true when requests are retried, raced, reversed and when the schema is rolled back.

**Live demo:** https://wallet-ledger-money-desk.demo.tanglement.ai (all money is made up)

## Try it (about three minutes)

1. The page opens with three accounts and a **Books: balanced** badge.
2. **Retry the same payment**: send one transfer three times with one key. One transfer posts, the other two return the first result. Then send it three times with a new key each time and watch the double charge a client without keys would cause.
3. **Spend more than you have**: an overdraft is refused with no partial entries. **Race two withdrawals** of the whole balance: one wins, one is refused, the balance never goes negative.
4. **Undo a payment**: press **Reverse** on a history row. A new row with opposite entries appears; the old row stays. A second reversal is refused.
5. **Ship and roll back**: roll the schema back to v1, post a transfer, migrate to v2. Every balance is unchanged. **Hand-edit a bad row** to see the reconcile check turn the badge red.

## What keeps the books right

| Risk | What stops it |
|---|---|
| A client retries after a timeout | A unique idempotency key per transfer; the retry returns the first result |
| The same key with a different amount | Refused with a conflict, never silently replayed |
| Overdraft or two requests racing | The balance check and the write share one `BEGIN IMMEDIATE` transaction |
| A half-written transfer | Entries are inserted in the same transaction; any failure rolls all of them back |
| A mistaken payment | A reversal posts opposite entries; history is append-only and a transfer reverses once |
| A bad deploy | Versioned migrations with a tested down step, and posting works on both versions |
| Drift | `reconcile` checks every transfer nets to zero, no user is overdrawn, and the house mirrors the users |

## Run it

Needs Node 22.13 or later. No dependencies.

```bash
cd projects/wallet-ledger-money-desk
npm start        # http://localhost:8080
npm test
```

## Technical details

- `src/ledger.js`: double-entry schema (`accounts`, `transfers`, `entries`), integer cents only, `node:sqlite`, migrations v1 and v2 with `down` steps.
- `src/server.js`: plain `node:http` JSON API and the page; `/health` for the host.
- `test/`: ledger invariants (idempotency, rollback, reversal, reconcile, migrate down and up, 200-transfer conservation) and API races.
- The demo runs one process and one SQLite file in memory, so a restart resets it. A production wallet would use Postgres with row locks or serializable transactions for the same checks.
