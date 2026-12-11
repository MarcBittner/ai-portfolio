# payment-order-ledger

Payment orders on a double-entry ledger. Money comes in by wire or ACH, goes out by ACH payout, and the ledger is matched against the bank statement at the end of the day. The page shows that the books balance after every click, and breaks the payment path on purpose to show it holds.

**Live:** https://payment-order-ledger.demo.tanglement.ai · Fictional accounts and money.

## Try this (about 3 minutes)

1. **Create payment orders.** Press **Incoming wire $50**, then **ACH payout $20**. The payout moves to pending and leaves the books only when the bank confirms it. Each order appears in the journal as debits and credits.
2. **Try to break it.** Send one bank webhook five times, fire 20 payment orders at once at an account that can fund only some of them, and deliver one payout confirmation eight times. A naive balance-only account is shown beside the ledger so the difference is visible.
3. **Reconcile to the bank statement.** Five breaks are waiting: a wire whose webhook never arrived, an incoming wire fee, an ACH return (R01), a payout the bank settled that the ledger still shows pending, and a message that tries to talk the AI into crediting $5,000. Ask for a fix, read the proposed journal entry, approve it.

## How money stays correct

- **One request, one effect.** Every payment order carries an idempotency key. A retry gets the first result back. The same key with a different amount is refused.
- **No overdraft under concurrency.** The write lock is taken before the balance is read, so two payment orders cannot both spend the same dollar.
- **Nothing is edited.** The database refuses updates and deletes on ledger entries. A mistake is fixed by posting a correcting entry.
- **Payouts are held, then settled.** Funds move to a pending account when the order is created and leave only when the bank confirms settlement; a repeated confirmation settles nothing.

## Where the AI is, and where it is not

The AI reads the bank's free-text memo and names one action from a fixed list. Code computes every amount and builds the journal entry. If the model proposes an action that does not fit the break, code rejects it and says so. A person approves before anything posts. If no model answers, fixed rules propose the action and the page labels it.

## Why this fits a full-stack payments engineering role

The work in such a role is APIs, banking infrastructure and financial workflows where accuracy and fault tolerance matter more than novelty. This demo is that work in small: an API for payment orders with idempotency keys, a double-entry ledger enforced by the database, a pending-then-settled payout lifecycle, and a daily reconciliation against the bank statement with every repair posted as a new, auditable entry. It goes from the API to the database to the screen in one small codebase.

## Run locally

```bash
cd projects/payment-order-ledger
pip install -e ".[dev]"
pytest -q
./run.sh   # http://localhost:8080
```

## Technical details

- Python 3.11, FastAPI, SQLite (one database per visitor), a single static page.
- Amounts are integer cents. Debits are positive and credits negative, so every journal sums to zero; a journal that does not is refused.
- `BEGIN IMMEDIATE` serialises writers, so the balance check and the posting happen under one lock.
- Triggers reject `UPDATE` and `DELETE` on `entry`.
- Model calls go through a shared free-tier LLM gateway (`LLM_GATEWAY_URL`); the memo is treated as untrusted input.
- Built from the card-pack-wallet-ledger demo in this repository, re-pointed at bank payment orders and statement reconciliation.
