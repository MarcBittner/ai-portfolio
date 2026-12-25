# Claims

- "A transaction with a non-integer amount, or lines that do not sum to zero, is refused." | src/payout_ledger/ledger.py:24 | pytest test_ledger_rejects_unbalanced_and_reverses passed
- "The ledger takes whole minor units that balance in each currency." | src/payout_ledger/ledger.py:15 | same test; live page trial balance AED 0, EUR 0
- "A correction is a new reversing transaction." | src/payout_ledger/ledger.py:33 | live page: Reverse added a rev_ entry, earlier entries unchanged
- "The limit: reversing a hold does not change the payout's status." | src/payout_ledger/api.py:96 | read reverse(): it posts to the ledger only
- "A repeated request returns the first payout." | src/payout_ledger/service.py:60 | live page: replay true, same id; different body 422
- "A retry after a timeout reuses the bank reference." | src/payout_ledger/service.py:91 | live page timeout_then_ok: timeout then filled; pytest test_timeout_retry_pays_once
- "Each payout has one reference for each bank route, so the bank that already accepted it does not pay twice." | src/payout_ledger/partners.py:27 | pytest test_timeout_retry_pays_once
- "Running a day's reconciliation twice adds no second break." | src/payout_ledger/service.py:133 | live page: run again returned rerun true, one break
- "After step 3, and if that day has not been run before, you see one break of 100 minor units." | src/payout_ledger/service.py:139 | live page: diff_minor -100
- "A quote carries a 60 second expiry that does not pass in the running demo." | src/payout_ledger/service.py:34 | read the code: only tests change now; ran create_payout, now stayed 0.0
- "A positive amount smaller than the fee is still accepted, and its payout fails." | src/payout_ledger/fx.py:20 | quoted 50 minor units: accepted, payout failed
- "Fee: 40 basis points with a floor of 100 minor units." | src/payout_ledger/fx.py:20 | read make_quote

- "Once a payout is made, its key is stored with the quote, beneficiary and bank behaviour, and changing one of those under that key is refused." | src/payout_ledger/service.py:59 | live page: different beneficiary under the key gave 422

## Not run

- The Dockerfile was not built. Run it was done with Python 3.13, not 3.11.

## Pictures

- Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
