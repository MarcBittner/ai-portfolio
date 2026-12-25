# Claims

- "The hold is committed in its own transaction" | src/instantpay/ledger.py:113 | pytest -q; live: timed-out payout left $60 in flight
- "once a payout exists for a key, that key with a different worker, amount or rail is refused." | src/instantpay/ledger.py:112 | read the code: fingerprint is worker, cents, rail
- "The simulated partner keeps one record per reference." | src/instantpay/ledger.py:141 | pytest -q (retry case)
- "a database trigger refuses updates to ledger rows" | src/instantpay/ledger.py:33 | pytest -q (test_entries_cannot_be_edited)
- "A late sent notice does not reopen a settled payout." | src/instantpay/ledger.py:15 | pytest -q (out_of_order case)
- "Three ledger checks and a list of breaks, with a button to apply the partner record" | src/instantpay/ledger.py:232 | live: Run reconciliation listed three Pass lines and one break
- "Limits: one request pays at most $10,000." | src/instantpay/api.py:17 | read api.py: cents le 1_000_000, MAX_PAYOUTS = 200
- "Set Partner behaviour to Sends the webhook twice, type 25 and press Get paid now." | src/instantpay/static/index.html:40 | live: the input was typed as 25

## Run

pytest -q: 11 passed. Try it steps 1 to 5 run on the live address with a headless browser; each showed what the step says.

## Not run

- uvicorn command on port 8000: run through the test client only.

## Pictures

Pending, added by script: docs/main.webp, docs/after.webp.

## Unsure

None.
