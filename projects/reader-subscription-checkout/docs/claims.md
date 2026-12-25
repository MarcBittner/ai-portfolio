# Claims

- "Everything in the request fails 60% of signups." | src/summary.ts:10 | opened the live page, Promo spike row read 60% errors; `facts()` printed 60%
- "Outbox and queue fails none and replies in 53 ms at p95." | src/sim.ts:123 | live page, Promo spike row read 53 ms and 0%
- "Untick Protections on (idempotency keys and an outbox)." | public/index.html:41 | live page, unticked, verdict read 2 charges of $8.00
- "Code picks the design, not the model." | src/sim.ts:131 | npm test; `check()` rejected "recommend the workflow engine" and accepted "keeping everything in the request and dropping the queue"
- "It takes the design with the fewest moving parts that meets the targets in all three cases." | src/sim.ts:131 | npm test; live proposal showed queue and workflow 3 of 3, queue picked
- "Code writes the summary when the model cannot." | src/summary.ts:41 | read every branch of summarize(); bad mode and a local run without LLM_GATEWAY_URL gave the code text
- "This covers no configured model, an error, an offline reply, no answer within 90 seconds by default and a draft that fails the check." | src/summary.ts:59 | read the branches; only the no-model and failed-check ones were run
- "A retried charge reuses its key." | src/flow.ts:122 | live trace: "same idempotency key: returned the first charge"
- "The signup event is saved with the subscriber." | src/flow.ts:70 | live failure table: Crash after saving, on = one charge, off = never charged
- "Runs one of seven cases, such as a double click or a crashed worker, and prints a trace" | src/flow.ts:22 | counted SCENARIOS; live table showed seven rows
- "The cases side by side" | src/flow.ts:147 | live failure table

## Not run

- Nothing skipped on the live page. The model replied once, from the hosted endpoint; no local run used a model.

## Pictures

pending

## Unsure

- none
