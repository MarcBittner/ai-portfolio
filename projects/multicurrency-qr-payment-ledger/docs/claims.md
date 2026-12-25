# Claims

- "A transaction has to balance." | src/ledger.ts:26 | npm test (unbalanced transaction rejected)
- "It does not judge the amount itself: the API accepts a negative payment." | src/payments.ts:38 | local POST /api/pay with local -25000 returned a payment
- "A retry returns the first payment." | src/payments.ts:31 | local: same key with another amount gave 409; another currency returned the first payment
- "Provider messages wait their turn." | src/payments.ts:57 | live button 3 showed parked then applied; local failed then settled both applied
- "Posted entries are not corrected in place." | src/ledger.ts:29 | read the Ledger class: only post adds
- "The app's code only adds to the journal, and reconciliation suggests a fix without posting it." | src/recon.ts:6 | read reconcile()
- "Everyone shares one ledger, so press Reset first." | src/server.ts:9 | read server.ts

## Not run

- Container build.

## Pictures

Pending.

## Numbers

- "The log shows a hold of 715 US cents at a locked rate." | src/fx.ts:20 | live button 1: hold 715 USD-cents
- "Exchange rates: fixed mid rates for THB, BRL and VND, less a spread of 0.6 percent." | src/fx.ts:4 | SPREAD = 0.006
- "Accounts: a seeded top-up gives the one wallet 500.00 US dollars." | src/payments.ts:19 | seed posts 50000 cents
