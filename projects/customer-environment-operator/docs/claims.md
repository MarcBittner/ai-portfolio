# Claims in the README of customer-environment-operator

For the reviewer: numbers that are computed or read from the running page, and what was not checked.

## Numbers

- 4.1 | schema.go, widen-id in one statement: 1,800 GB at 150 MB a second, times 1.2, plus the 40 second query, in hours
- 6.1 | schema.go, widen-id in safe steps: three blocking steps of 0.05 s, each after a wait of at most 2 s
- 13.8 | main_test.go, TestPipelineCriticalPath checks 13.79 to 13.81 minutes
- 46 | main_test.go, the time before any change

## Sentences

- "Some software companies give each customer a separate copy of the product, with its own database." | cluster.go:23 | read: a database is one of the parts made for each customer
- "It also plans changes to one very large example table without a long stop" | main_test.go:111 | ran the tests; the table is separate from the customers' databases
- "Each step first looks at what the customer already has, so another pass over a settled customer changes nothing." | cluster.go:221 | ran one more pass on settled customers, with all nodes up and with one down: 0 changes, same state

## Not run

- Every Try it step was run on the live address. Every command in Run it was run, with Go 1.24. Go 1.22 itself was not tried; it is the version in `go.mod`.
- The container image was not built, and the README does not mention it.

## Pictures

Taken by us from the live address with a headless browser at 1360 px width, with no change to the page. `main.webp` shows step 2 with the node still down. `after.webp` shows step 4. Both are cropped at the top or bottom only.

## Unsure

Nothing. Sentences that could not be proved were left out.
