# Payroll batch ledger guard

A small backend for the part of payroll where mistakes are expensive: getting a batch of direct-deposit credits accepted exactly once, recorded correctly, and reversible when the bank sends one back.

## What it shows

- **A file that is checked before anything is written.** The ACH credit file is fixed-width. The service checks record width, the routing-number check digit, the batch control totals (entry count, entry hash, credit total), duplicate trace numbers and the transaction code. A bad file is refused with the record number and reason, and leaves no trace.
- **Retries that cannot double-pay.** A submission carries an idempotency key. The same key with the same file returns the first result; the same key with a different file is a conflict.
- **A ledger that explains itself.** Every payment posts balanced double-entry legs (employer funding, in transit, employee paid). Settling and returning move money between accounts through the same code path, and an illegal transition (settle twice, return a returned payment) is refused.
- **Checks that can fail.** After each step the invariant suite runs: the journal nets to zero, every posting balances, each payment's ledger position matches its status, batch totals match payment sums. The page can run the same suite against a deliberately broken copy (dropped leg, edited amount, skipped status change) to show each check does catch its failure.

## Try it (about 3 minutes)

1. Open the page. The tampered-total file is loaded: submit it and read the rejection.
2. Load the good file and submit it. Submit again with the same key: it is a replay.
3. Settle payment 1, then return it as R01. The balances move back.
4. Press each corruption button and watch the matching check fail.

## Run locally

```
pip install -e ".[dev]"
pytest
uvicorn plg.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, stdlib `sqlite3` (in-memory, rebuilt on start; `CHECK` constraints on amounts and status, `UNIQUE` on trace and idempotency key).
- Amounts are integer cents throughout. Each state change is one transaction with rollback; a lock serialises writers.
- `nacha.py` builds and parses 94-character records, 3-7-1 routing check digit, entry hash modulo 10^10. `ledger.py` holds the ledger, state machine and invariants. `api.py` is the HTTP layer.
- Tests (`tests/test_core.py`) assert specific numbers (balances in cents, record numbers in issues) and include one test per corruption showing the invariant suite fails on it while passing on the real ledger, so the checks are not tautological.
- No external services; no LLM is involved. `GET /health` returns 200.
