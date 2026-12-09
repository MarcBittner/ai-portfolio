# benefit-payout-run-desk

A government-benefit payout run you can read in an afternoon: submit a batch of payments, survive timeouts and double submissions without paying anyone twice, keep a ledger that always balances, and reconcile against the bank's return file.

## What it shows

- **Idempotent submission.** Every payment has a key derived from the program and the recipient. Submitting the same batch twice creates no second payment. Turn the keys off and the page shows the money paid twice.
- **Bounded retries.** A rail timeout is retried up to three times under the same key; a bank rejection is final and the money returns to the program account.
- **A double-entry ledger.** Every movement debits one account and credits another. The page checks that funding equals paid out plus in flight, and that nothing is stuck in flight.
- **Holds before money moves.** Recipients who fail the identity check are never sent to a rail.
- **Reconciliation.** Our settled payments are matched to the bank file by key. The problem file contains an amount mismatch, a duplicate, a missing payment and an unknown one.
- **A checked note.** A model drafts the operations note; code rejects it if it uses a number or payment id that is not in the reconciliation, or says everything matched when it did not.

## Try it (about 3 minutes)

1. Press **Run the payout batch** with the defaults: 21 payments, 4 retried, 21 duplicate submissions blocked, nobody paid twice.
2. Untick **Idempotency keys on** and run again: the page reports the money paid twice.
3. Run again with the defaults, press **Clean file**: no breaks.
4. Press **File with problems**: four breaks, each with our amount and the bank's.
5. Press **Draft the operations note** and read the label under it.

## Technical details

- Python 3.11, FastAPI, one static page; state is in memory and rebuilt on every run. Amounts are integer cents. The rail is simulated and deterministic: every fifth recipient times out on the first attempt, every eleventh has a bad account.
- `engine.py`: key derivation (`sha256` of program and recipient), submit with replay, retry loop, ledger postings, balances, bank file generation and reconciliation. `llm.py`: shared gateway client and note checks.
- If the gateway is missing, busy or offline, the code-written note is shown and labelled.
- Endpoints: `GET /health`, `GET /api/recipients`, `POST /api/run`, `POST /api/reconcile`.
- Tests: `pytest -q`; lint: `ruff check src tests`. Container listens on `$PORT`.
- Not covered: real payment rails, network partitions between submit and ledger write, or settlement timing across days.
