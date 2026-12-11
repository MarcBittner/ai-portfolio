# rewards-payout-run-desk

A business rewards campaign, sent end to end: a company pays survey incentives to 24 people in 8 countries, each redeeming as a gift card, PayPal or a bank transfer. The run survives provider timeouts and double submissions without paying anyone twice, keeps a ledger that always balances against the campaign's funding, and reconciles against the provider's settlement file.

**Live:** https://rewards-payout-run-desk.demo.tanglement.ai. All data is synthetic.

## What it shows

- **Idempotent submission.** Every payout has a key derived from the campaign and the recipient. Submitting the same campaign twice creates no second payout. Turn the keys off and the page shows the money paid twice.
- **Bounded retries.** A provider timeout is retried up to three times under the same key; a rejection is final and the money returns to the campaign's funding balance.
- **A double-entry ledger.** Every movement debits one account and credits another. The page checks that funding equals paid out plus in flight, and that nothing is stuck in flight.
- **Holds before money moves.** Recipients flagged for fraud review are never sent to a provider.
- **Reconciliation.** Settled payouts are matched to the provider's settlement file by key. The problem file contains an amount mismatch, a duplicate, a missing payout and an unknown one.
- **A checked note.** A model drafts the note to customer support; code rejects it if it uses a number or payment id that is not in the reconciliation, or says everything matched when it did not.

## Try it (about 3 minutes)

1. Press **Send the rewards campaign** with the defaults: 21 payouts, 4 retried, 21 duplicate submissions blocked, nobody paid twice.
2. Untick **Idempotency keys on** and send again: the page reports the money paid twice.
3. Send again with the defaults, press **Clean file**: no breaks.
4. Press **File with problems**: four breaks, each with our amount and the provider's.
5. Press **Draft the operations note with the model** and read the label under it.

## Why this fits a payouts platform engineering role

A payouts product looks like a few clicks to the customer and is mostly correctness work underneath: a retry must never send a second gift card, every dollar of a customer's funding balance has to be accounted for, and when a redemption provider's file disagrees, support needs an accurate answer fast. This demo puts those three problems on one page. AI is used where it is safe, to word the note, and every number it writes is checked by code before anyone sees it.

## Technical details

- Python 3.11, FastAPI, one static page; state is in memory and rebuilt on every run. Amounts are integer cents. The provider is simulated and deterministic: every fifth recipient times out on the first attempt, every eleventh has a bad account.
- `engine.py`: key derivation (`sha256` of campaign and recipient), submit with replay, retry loop, ledger postings, balances, settlement file generation and reconciliation. `llm.py`: shared gateway client and note checks.
- Variant of `benefit-payout-run-desk` with business-rewards data; the engine is the same.
