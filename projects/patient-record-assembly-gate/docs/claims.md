# Claims

- "A blocked change cannot be approved through the app." | src/pagate/api.py:91 | live: risky change then Approve
- "The approval request is refused when any check failed." | src/pagate/api.py:91 | tests/test_app.py blocked approval 409
- "A change that lowers the merge threshold, stops dropping unauthorized records or stops removing identifiers is blocked." | src/pagate/domain.py:129 | live risky change: FAIL rows
- "The share sent to review may go down, if the estimate and the review queue both stay within their limits." | src/pagate/domain.py:128 | live Oncology case: 60 to 21 passed
- "Four invented cases, with fields you can edit" | src/pagate/domain.py:31 | live page
- "The limit is 1 per 1,000 records." | src/pagate/domain.py:15 | read the constant

## Not run

- none

## Pictures

pending

## Unsure

- none
