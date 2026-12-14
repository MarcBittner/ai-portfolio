# transaction-api-burst-ledger

A transaction-processing API for high-volume, concurrent callers. Idempotency keys, one write lock and a double-entry ledger keep every request to exactly one effect while a burst of retried calls hits it. The page runs a 240-call burst and reports throughput, p95 latency and whether the books still balance.

**Live:** https://transaction-api-burst-ledger.demo.tanglement.ai · Fictional accounts and money.

## Try this (about 3 minutes)

1. **Create payment orders.** Press **Incoming wire $50**, then **ACH payout $20**. The payout moves to pending and leaves the books only when the bank confirms it. Each order appears in the journal as debits and credits.
2. **Run the burst.** Press **240 concurrent API calls**: 64 in flight over 120 payment keys. Read posted vs replayed, calls per second, p95 latency and the balance check.
3. **Try to break it.** Send one bank webhook five times, fire 20 payment orders at once at an account that can fund only some of them, and deliver one payout confirmation eight times. A naive balance-only account is shown beside the ledger so the difference is visible.
4. **Reconcile to the bank statement.** Five breaks are waiting: a wire whose webhook never arrived, an incoming wire fee, an ACH return (R01), a payout the bank settled that the ledger still shows pending, and a message that tries to talk the AI into crediting $5,000. Ask for a fix, read the proposed journal entry, approve it.

## How money stays correct

- **One request, one effect.** Every payment order carries an idempotency key. A retry gets the first result back. The same key with a different amount is refused.
- **No overdraft under concurrency.** The write lock is taken before the balance is read, so two payment orders cannot both spend the same dollar.
- **Nothing is edited.** The database refuses updates and deletes on ledger entries. A mistake is fixed by posting a correcting entry.
- **Payouts are held, then settled.** Funds move to a pending account when the order is created and leave only when the bank confirms settlement; a repeated confirmation settles nothing.

## Where the AI is, and where it is not

The AI reads the bank's free-text memo and names one action from a fixed list. Code computes every amount and builds the journal entry. If the model proposes an action that does not fit the break, code rejects it and says so. A person approves before anything posts. If no model answers, fixed rules propose the action and the page labels it.

## Why this fits a staff platform engineer role on a high-volume transaction API

The role is leading the design of API-driven transaction processing: concurrency control, data consistency, fault tolerance and low latency under load. This variant puts those four on the first screen. The burst test sends 240 API calls over 120 distinct payment keys with 64 in flight; each key posts exactly once, the replays return the first result, the ledger still balances, and the page prints calls per second and p95 latency. Language: Python (FastAPI), the same pattern as a Go or C++ service: key-checked writes, serialised writers, append-only storage.

## Run locally

```bash
cd projects/transaction-api-burst-ledger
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
- Variant of the payment-order-ledger demo in this repository, with a concurrent burst scenario and load figures added. SQLite with one writer lock is a demo choice; the numbers are for a single 0.5 CPU container, not a capacity claim.
