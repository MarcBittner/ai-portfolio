# Claims

Checked with Node 22 and MongoDB 7.0.14: `npm test` (12 of 12 pass) and a Chromium walk of the live address.

- "One database update claims a job." | src/store.ts:134 | test "two workers never take the same job"
- "A worker takes the oldest waiting job in a single step, so two workers do not claim it at once." | src/store.ts:134 | same test
- "The limit: a worker that stalls past its 4 second lease can be working beside its replacement." | src/store.ts:54 | read the code
- "A dead worker's job is taken over." | src/store.ts:134 | live: Crash a worker mid-job showed lease expired, taken over, published
- "A live worker renews its lease, and an expired lease lets another repeat the job." | src/worker.ts:10 | same walk
- "The limit: a job that kills its worker each time is taken again with no cap." | src/store.ts:134 | read the code: claim does not look at attempts
- "Errors are retried, then parked." | src/store.ts:162 | live: database errors reached dead letter at attempt 3
- "A write error gets three attempts with growing waits." | src/store.ts:54 | live history: retry in 700 ms, then 1400 ms
- "A document that cannot be parsed as an SBOM goes to dead letter at once." | src/worker.ts:50 | live: broken upload, attempt 1
- "A late finish does not restore old data." | src/worker.ts:57 | test "an older upload finishing late does not replace the newer one"
- "A product is replaced only by an upload that arrived later." | src/worker.ts:57 | same test
- "A full queue answers 429." | src/app.ts:61 | test "a full queue pushes back with 429"
- "It holds 200 waiting or running jobs." | src/store.ts:54 | read the code (queueLimit 200)
- "The limit: uploads arriving together can push it past that." | src/store.ts:99 | read the code: count, then insert
- "For each, the affected products and one shortest chain to the flawed part, first six shown" | src/app.ts:115 | read the code

## Not run

- `docker build`: not run, images are not built here.

## Pictures

- pending

## Unsure

- none
