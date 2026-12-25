# Claims

- "The API enforces the role, document and second-person rules." | src/api.js:81 | npm test: a clerk approving gets 403, submit without a document 422, the submitter approving 403
- "A decision must send the current version." | src/api.js:84 | npm test: a return sent with the version from before an approval gets 409
- "A period is paid once." | src/api.js:127 | npm test: a second pay run returns repeated true with the same total; Run pay pressed twice on the live demo
- "Back pay can be checked by hand." | src/pay.js:12 | npm test: back pay uses 30-day months; live demo PA-1003 showed 20 days, $260.00
- "the amount is from $0 to $50,000 a month and differs from the current one, the effective date is no more than 12 months before the start of this month" | src/api.js:58 | read the checks in parseChange
- "picking a role returns a signed token that expires after one hour" | src/auth.js:14 | read issueToken (3600 seconds)

## Not run

- The container image was not built.

## Pictures

pending

## Unsure

none
