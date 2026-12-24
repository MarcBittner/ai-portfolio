# Claims and how they were checked

For the reviewer. Lines refer to this project. "Local build" means the production build, started with the commands in the README and driven in Chromium or with direct requests.

## Claims

- "A retry after a lost reply books once." | src/lib/erp.js:25 | Lost reply with the key check on: one order. With it off: two. Sent the same quote twice: two keys, two orders, reconciliation reported agreement.
- "An unknown part goes to a person." | src/lib/erp.js:47 | Chose the unknown part fault: status "Needs a person", no attempts in the log, then booked after the button.
- "Code review reads the parsed code, not the text." | src/lib/review.js:45 | Sent samples to the local build: comment not flagged, loop body flagged, helper method not flagged. The for-each header case is in test/app.test.js.
- "A roof that breaks a rule gets no price." | src/lib/pricing.js:26 | Blocked in the local build with the thin membrane, priced with the thick one. The button stays disabled until the box is ticked.
- "The partner's handler goes back with 6 findings, 4 of them blocking." | src/lib/review.js:77 | Pressed the button in the local build: "6 finding(s), 4 of them blocking."
- "A query in a for-each header runs once and is allowed, unless that loop sits inside another." | src/lib/review.js:69 | Ran the review on a for-each header alone: no findings. The same loop inside a counting loop: "Query inside a loop".
- "One gap: a query in the condition of a `while` or a counting `for` runs on each pass, and the review misses it when no other loop is around it." | src/lib/review.js:70 | Ran the review on `while ([SELECT COUNT() FROM Account] > 0)`, the same in capitals, and `i < [SELECT COUNT() FROM Account]` in a counting loop: no findings and "Ready for human review". The `while` inside a for-each loop was flagged.

## Not run

- The Try it steps on the live address: the network of this session refuses that host. The same steps were done on the local build.
- Whether the badge links and the live address answer: refused for the same reason, so the check ran with `--no-net`.

## Pictures

- `docs/main.webp`: pending. Should show: The quote screen with materials and the price waterfall.
- `docs/after.webp`: pending. Should show: A lost reply that booked one order twice, found by reconciliation.

## Unsure

- Nothing left in the README that could not be traced to the code or a run.
