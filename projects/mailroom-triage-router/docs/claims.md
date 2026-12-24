# Claims

- "A blocked proposal cannot be approved through the app." | src/mailtriage/api.py:91 | live: risky change then Approve
- "The approval request is refused when any check failed." | src/mailtriage/api.py:91 | tests/test_app.py blocked approval 409
- "A proposal with a different kind is blocked." | src/mailtriage/domain.py:148 | live risky change
- "For a check, the payee and amount in the proposal must equal the ones read from the text." | src/mailtriage/domain.py:153 | live bad proposals and eval guard
- "Five invented letters, with fields you can edit" | src/mailtriage/domain.py:43 | live page
- "A letter read as a check is held for review when the payee differs from the addressee, or when the first date read from it is more than 180 days before the app's fixed date, 2026-12-08." | src/mailtriage/domain.py:93 | live stale and wrong-payee cases; eval

## Not run

- none

## Pictures

pending

## Unsure

- none
