# Claims

"Attack script" means events posted to `sh start.sh` against a local PostgreSQL 16.

- "The line under the buttons reads 33 events queued, 4 repeats ignored, 1 rejected." | src/sample.ts:30 | live demo step 1: that line
- "Within about 20 seconds **Set aside** reads 4 and **Orders paid twice** reads 0." | src/queue.ts:108 | live demo: after 14 s, Set aside 4, paid twice 0
- "**Order history** shows four attempts and the reason: the creator has no commission rate for that campaign." | src/queue.ts:6 | live demo step 2: attempts 1 to 4, then set aside
- "**Set aside** drops to 1, and the history ends with the commission and how it was worked out." | src/queue.ts:140 | live demo step 3: Set aside 1, "12% of $75.99 is $9.12"
- "An accepted event has a job." | src/queue.ts:38 | `npm test`; read the transaction
- "A dead worker does not keep a job." | src/queue.ts:46 | live demo step 4: taken over by a new worker process
- "A claim is committed on its own with a time limit of 4 seconds, and `for update skip locked` keeps two workers from claiming one row together." | src/queue.ts:53 | `npm test`: two workers never claim the same job
- "Money and history are saved together." | src/queue.ts:99 | `npm test`: a worker that fails before commit leaves no money
- "The ledger entry, job state and history line share a transaction, and one order can hold one credit and one reversal." | src/db.ts:30 | attack script: a second sale for order Z1 left one 800 cent credit while its history said $40.00
- "The crediting rules are plain functions." | src/decide.ts:66 | `npm test`: decide tests run without a database
- "**Limits:** 8 sample batches before a reset, and `/api/events` refuses a very large body." | src/server.ts:11 | read the constants and the body reader

- "**Retries:** an event that cannot be credited yet waits 1.5, 3 and then 6 seconds. A takeover counts as a try." | src/queue.ts:109 | live demo history: "Trying again in 1.5 s", 3 s, 6 s, then set aside
- "Under **Orders (set aside first)**, click ORD-1028." | src/sample.ts:23 | live demo step 2

## Not run

- `docker build`: not printed as a command and not run.
- Node 22.18: tried with 22.24.

## Pictures

Pending: `main.webp` and `after.webp` are added later by a script.

## Unsure

Nothing.
