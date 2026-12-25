# Claims

- "Code computes the amounts." | src/payment_ledger/recon.py:128 | live: proposal journal built for the $5,000 message and others
- "An action that does not fit is rejected." | src/payment_ledger/recon.py:136 | live: model proposed post_missing_deposit for the message, code rejected it
- "Posting takes a separate approval." | src/payment_ledger/recon.py:155 | live: nothing posted until Approve and post was pressed
- "A repeated key returns the first result." | src/payment_ledger/ledger.py:87 | live: webhook 5 times, $20.00 credited once; pytest ran
- "The accounts and money are invented." | src/payment_ledger/recon.py:42 | read seed
- "Under **Reconcile to the bank statement**, five breaks wait." | src/payment_ledger/recon.py:42 | live: 5 open
- "Ask for a fix on the message that asks for $5,000.00." | src/payment_ledger/recon.py:60 | live: held for a person
- "Privacy: one database per visitor, up to 100." | src/payment_ledger/api.py:20 | read api.py

## Not run

- `pip install -e ".[dev]"`, `./run.sh` as printed: dependencies installed with uv; pytest ran with PYTHONPATH=src.

## Pictures

pending

## Unsure

none
