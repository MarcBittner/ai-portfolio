# Claims

Run locally on 2026-12-24 with Node 22: `npm ci`, `npm run typecheck`, `npm test` (10 passed), `npm start`.

- "Visitors share the vendors, so first set all five to **ok** under **Vendors and circuit breakers** and wait five seconds." | src/breaker.ts:28 | set one vendor down until its breaker opened, then back to ok: a check at once ended with four answers, 4 times of 4; a check three seconds later had five
- "Five vendors answer, each with a decision and a score, and the check ends as **completed**." | src/engine.ts:28 | did step 1 in the local app: five rows, status completed; with registry-lookup left on down: four answers
- "Four vendors finish." | src/engine.ts:68 | did step 2 in the local app: four results, aml dead-lettered after 4 attempts, status needs_attention
- "All five vendors refuse its country for good, so there are no retries and no replay button." | src/vendors.ts:149 | did step 4 in the local app: five dead letters marked permanent, no Replay button
- "With an empty queue, 20 checks are accepted and 40 are refused." | src/engine.ts:62 | did step 5 in the local app: "accepted 20, rejected with backpressure 40"; each burst check has two jobs and the mark is 40
- "Then press **Hit free key 8x**: calls after the fifth start to answer 429, too many requests." | src/api.ts:21 | did it in the local app: 404 five times, because the page asks for a check that does not exist, then 429 three times
- "On a slow connection fewer do, or none." | src/api.ts:21 | the key gets one call back per second; eight calls with a set clock: three 429 at 100 ms per call, two at 190 ms, one at 400 ms, none at 500 ms
- "**One contract hides five formats.**" | src/engine.ts:75 | test "every vendor adapter emits the internal contract for every sample subject" passes; gave the check function a score of 500 and a missing vendor: both refused
- "**A broken vendor does not hold up the others.**" | src/bus.ts:155 | step 2: the other four finished while the broken one was still retrying; after four attempts it was a dead letter
- "**A failing vendor gets a pause.**" | src/breaker.ts:28 | set a vendor to down and sent several checks: breaker open, jobs dead-lettered with "circuit open, call skipped"
- "**Too much work is refused, not hidden.**" | src/bus.ts:77 | step 5, and the test "backpressure: at the high watermark new work is refused with 503 and Retry-After, none is lost" passes
- "A check gets 503 and a time to come back if its own jobs would bring the queue above 40." | src/engine.ts:62 | stopped the workers and filled the queue: two jobs accepted at 38 waiting and refused at 39; one job accepted at 39 and refused at 40
- "A full check has five jobs, so it is refused from 36 waiting." | src/engine.ts:62 | same run: accepted at 35, 503 with Retry-After at 36
- "**A repeated request starts one check.**" | src/api.ts:78 | sent one key twice with different bodies: 202, then 200 with the first check
- "A replay is accepted even when the queue is full." | src/bus.ts:105 | read in the code: replay appends without the mark that publish checks

## Not run

- Live address: this session's network refuses it. All Try it steps were done in a browser on the local build.
- Replay on a full queue: read in the code, not forced.

## Pictures

Pending. `docs/main.webp`: after Try it step 1. `docs/after.webp`: after step 2, before the replay.

## Unsure

Nothing.
