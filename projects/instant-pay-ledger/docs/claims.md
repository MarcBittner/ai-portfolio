# Claims

No bold claim or table row in the README uses an absolute word, and it states no computed number.

- "The hold is committed in its own transaction" | src/instantpay/ledger.py:111 | pytest -q (timeout case)
- "The idempotency key is unique in the database" | src/instantpay/ledger.py:28 | pytest -q (double request case)
- "a database trigger refuses updates to ledger rows" | src/instantpay/ledger.py:33 | pytest -q (test_entries_cannot_be_edited)
- "A late webhook does not reopen a settled payout" | src/instantpay/ledger.py:15 | pytest -q (stale webhook case)
