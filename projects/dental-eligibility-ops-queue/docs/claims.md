# Claims

- "You see \"10 checks queued, 0 duplicates ignored.\"" | src/payer.ts:35 | local step 1
- "Within about 20 seconds the statuses settle." | src/queue.ts:7 | local run: all ten settled within 16 s
- "You see \"0 checks queued, 10 duplicates ignored.\"" | src/queue.ts:19 | local step 2; npm test
- "Open `D. Lindqvist`, where the insurer failed on all 4 tries." | src/payer.ts:64 | local step 4
- "**The model's reading changes no status.** Verified or needs review is set by code from the insurer's answer, or from the lack of one." | src/queue.ts:64 | read process and read-note route
- "**A model claim needs a quote.** A claimed referral, prior authorization or visit limit is dropped unless its quote is found in the note." | src/domain.ts:62 | npm test invented quote
- "**A failed model call is labelled.**" | src/llm.ts:25 | npm test 503 case; read the catch
- "**A flagged visit waits for a button press.** An approved check is not decided again." | src/queue.ts:102 | local step 3; npm test
- "A temporary failure waits about 1, 2 and then 4 seconds, or longer if the insurer asks, and the fourth try sends the visit to review." | src/domain.ts:21 | local history showed 1.0, 2.2, 4.6 s
- "A worker claims one job with `FOR UPDATE SKIP LOCKED`, soonest visit first, and holds it for 5 seconds." | src/queue.ts:35 | npm test on PostgreSQL 16
- "Loading a file first deletes checks older than one hour, from all queues, and is refused above 3000 stored checks." | src/server.ts:43 | read the route
- "its twelve notes were written alongside the reader" | src/evalset.ts:5 | npm run eval: 12 notes, 1 known miss

## Not run

- The live demo: there is none (`scripts/not-live-demos.txt`). The Try it steps were run on a local build against PostgreSQL 16.
- A model gateway: not set, so the model button showed the rules reading.
- `docker build`: not printed and not run.

## Pictures

Pending: `main.webp` and `after.webp` are added later by a script.

## Unsure

Nothing.
