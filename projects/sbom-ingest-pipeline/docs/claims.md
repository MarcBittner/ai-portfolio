# Claims

Checked with Node 22 and MongoDB 7.0.14: `npm test` (12 of 12 pass) and a Chromium walk of the live address.

- "One database update claims a job." | src/store.ts:134 | test "two workers never take the same job"
- "A worker takes the oldest job that is ready to run in a single step, so two workers do not claim it at once." | src/store.ts:134 | same test
- "The limit: a worker that stalls past its 4 second lease can be working beside its replacement." | src/store.ts:54 | read the code
- "A dead worker's job is taken over." | src/store.ts:134 | live: Crash a worker mid-job showed lease expired, taken over, published
- "A live worker renews its lease, and an expired lease lets the job be taken again." | src/worker.ts:10 | same walk
- "The limit: a job that kills its worker each time is taken again with no cap." | src/store.ts:134 | read the code: claim does not look at attempts
- "Errors are retried, then parked." | src/store.ts:162 | live: database errors reached dead letter at attempt 3
- "A write error is retried with growing waits, up to three attempts in all, takeovers included." | src/store.ts:54 | live history: retry in 700 ms, then 1400 ms
- "A document that fails the parser's own checks goes to dead letter at once." | src/worker.ts:50 | live: broken upload, attempt 1
- "A late finish does not restore old data." | src/worker.ts:57 | test "an older upload finishing late does not replace the newer one"
- "A product is replaced only by an upload that arrived later." | src/worker.ts:57 | same test
- "A full queue turns new uploads away." | src/app.ts:61 | test "a full queue pushes back with 429"
- "A new document gets 429 when 200 jobs are waiting or running." | src/store.ts:54 | read the code (queueLimit 200)
- "The limit: uploads arriving together can push it past that." | src/store.ts:99 | read the code: count, then insert
- "For each, the affected components and a chain where the file's DEPENDS_ON or dependsOn links reach the part, first six shown" | src/app.ts:115 | read the code

## Not run

- `docker build`: not run, images are not built here.

## Pictures

- pending

## Unsure

- none
