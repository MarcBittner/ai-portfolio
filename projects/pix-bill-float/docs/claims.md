# Claims

- "Rules decide, a model rewords." | src/explain.ts:48 | npm test: a model answer that changes a number is discarded
- "A second tap sends no second payment." | src/session.ts:57 | npm test: a double tap sends one Pix; live demo Tap again
- "A repeated bank notice moves money once." | src/session.ts:88 | npm test: a repeated repayment notice moves money once
- "Money is whole centavos in a double entry ledger." | src/ledger.ts:8 | npm test: an unbalanced entry is rejected
- "A damaged code is refused." | src/brcode.ts:26 | npm test: a tampered amount is refused; live demo showed the check digits error
- "a fee of 0.3% a day rounded up" | src/credit.ts:5 | read DAILY_FEE_BPS (30 hundredths of a percent)
- "three checks, the fee and a 14 day cash chart" | src/cashflow.ts:6 | live demo

## Not run

- The container image was not built. No model gateway was set up.

## Pictures

pending

## Unsure

none
