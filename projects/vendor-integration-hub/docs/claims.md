# Claims

Run locally on 2026-12-24 with Node 22: `npm ci`, `npm run typecheck`, `npm test` (10 passed), `npm start`.

- "Five vendors answer, each with a decision and a score, and the check ends as **completed**." | src/engine.ts:28 | did step 1 in the local app: five rows, status completed
- "Four vendors finish." | src/engine.ts:68 | did step 2 in the local app: four results, aml dead-lettered after 4 attempts, status needs_attention
- "With an empty queue, 20 checks are accepted and 40 are refused." | src/engine.ts:62 | did step 5 in the local app: "accepted 20, rejected with backpressure 40"; each burst check has two jobs and the mark is 40
- "Then press **Hit free key 8x**: after a burst of five, calls start to answer 429, too many requests." | src/api.ts:21 | did it in the local app: 404 five times, because the page asks for a check that does not exist, then 429; on the live address one later call got through
- "**One contract hides five formats.**" | src/engine.ts:75 | test "every vendor adapter emits the internal contract for every sample subject" passes; gave the check function a score of 500 and a missing vendor: both refused
- "**A broken vendor's jobs wait outside the queue.**" | src/bus.ts:155 | step 2: the other four finished while the broken one was still retrying; after four attempts it was a dead letter
- "**A failing vendor gets a pause.**" | src/breaker.ts:28 | set a vendor to down and sent several checks: breaker open, jobs dead-lettered with "circuit open, call skipped"
- "A replay is accepted even when the queue is full." | src/bus.ts:105 | read in the code: replay appends without the mark that publish checks

- "The latest eight checks with their status" | src/api.ts:141 | read the code: the state answer holds the last 8 checks

## Not run

- Nothing in Try it. All Try it steps were done in a browser on the local build and on the live address.
- Replay on a full queue: read in the code, not forced.

## Pictures

Pending. `docs/main.webp`: after Try it step 1. `docs/after.webp`: after step 2, before the replay.

## Unsure

Nothing.
