# Claims
- "**No order without consent.**" | src/orders.service.ts:77 | npm test (21 passed) includes "is rejected before consent is recorded"
- "**The same key gives the same order.**" | src/db.ts:14 | browser: Double-submit (same key) gave 2 requests, 1 order, 1 replay
- "**A lab outage does not lose the order.**" | src/orders.service.ts:7 | browser: "Lab API fails 3 times" then Place order gave 3 attempts and Retry
- "**A result is stored once.**" | src/results.service.ts:81 | browser: Deliver twice answered "duplicate ignored"
- "**Lab results must be signed.**" | src/labs.ts:19 | browser: Bad signature answered HTTP 401
- "a report built from a lab result is checked against the FHIR R4 schema before it is stored" | src/results.service.ts:109 | code read; tests passed
- "copies older than two hours can be removed when a new copy is made, up to 200 at once" | src/seed.ts:77 | code read
- "the code does not wait" | src/orders.service.ts:140 | code read
- "Forty invented patients" | src/seed.ts:20 | header reads "40 patients"

## Not run
- Try it step 5: the Repair buttons were seen, not pressed. The server behind them is covered by npm test.
## Pictures
- pending. The app footer names an organisation; see the report.
## Unsure
- none
