# Claims

- "Code writes the note first." | src/payout_desk/api.py:65 | facts() is built before any model call
- "The check looks up `PAY-` ids and plain numbers in the reconciliation text and rejects a note on a mismatch it finds." | src/payout_desk/llm.py:56 | tests cover it; "thirty" as a word passed check_note
- "The page says why, and shows rejected text below the reason." | src/payout_desk/static/index.html:66 | read the draft handler
- "With keys on, a second submission in the same run returns the first payment." | src/payout_desk/engine.py:52 | run with keys on: 21 blocked
- "A new run starts from an empty ledger." | src/payout_desk/api.py:47 | each /api/run builds a new Run
- "Each movement debits one account and credits another, and the page checks that funding equals paid out plus in flight." | src/payout_desk/engine.py:44 | keys off run: ledger ok with 167500 cents paid twice
- "You see 21 payouts, 4 retried and 21 duplicate submissions blocked." | src/payout_desk/engine.py:115 | live page walk
- "Each payment gets at most three attempts." | src/payout_desk/engine.py:60 | read the loop
- "**Holds:** three recipients are flagged for fraud review and are not sent to the provider." | src/payout_desk/engine.py:19 | run shows R008, R016, R024 held
- "Runs a campaign of 24 recipients, three of them held, paying by gift card, PayPal or bank transfer, with switches for timeouts, double submission and keys" | src/payout_desk/engine.py:16 | read recipients()
- "Needs Python 3.11 or newer. Run from this folder. The app is then on port 8000." | pyproject.toml:11 | installed and tested in a copy

## Not run

- Every Try it step was run on the live page.

## Pictures

- pending

## Unsure

- None.
