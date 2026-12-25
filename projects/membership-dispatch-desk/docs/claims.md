# Claims

- "One function decides each move." | src/jobs.ts:34 | npm test, move rules
- "Limit: it covers moves, not who may read a job." | src/router.ts:93 | read GET /api/jobs/:id
- "Only the owner starts or closes a job." | src/jobs.ts:42 | step 5 on the live demo: refused with 403
- "Closing also needs a completion note." | src/jobs.ts:43 | npm test, closing needs a note
- "A known long job needs an ops lead." | src/jobs.ts:54 | step 2 on the live demo: 422
- "Limit: a new clear request has no estimate yet, so it can be assigned without one." | src/jobs.ts:54 | read create and mayMove
- "A handyman holds at most three active jobs." | src/jobs.ts:56 | step 4 on the live demo: 409
- "A vague request waits for scoping." | src/router.ts:118 | step 1 on the live demo
- "Walks six moves, some of them refused" | web/main.tsx:65 | pressed six steps
- "The trace keeps 40 calls and the page shows 12." | src/router.ts:52 | read
- "A sign-in token lasts up to 15 minutes" | src/auth.ts:18 | npm test, expired token refused
- "Above 4 hours" | src/jobs.ts:15 | step 2 on the live demo

## Not run

- Run it: `git clone` was not run; a copy of the folder was used.
- Try it: all six steps were pressed on the live address with a headless browser.

## Pictures

Pending.

## Unsure

Nothing.
