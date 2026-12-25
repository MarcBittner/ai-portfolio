# Claims

Run locally on 2026-12-24 with Node 22: `npm ci`, `npm run typecheck`, `npm test` (22 passed), `npm start`. The nine-step guided walk on the page was run to the end as well. The Try it steps were walked on the live address on 2026-12-25.

- "The agent offers two times and books the second." | test/runtime.test.ts:15 | did step 1 in the local app: booked for 10:00, the second time offered
- "The agent sends the caller to the on-call vet and ends the call without booking." | src/tools.ts:175 | did step 2 in the local app and read the reply; test "emergency goes to triage and a warm transfer, never to booking" passes
- "The saved booking goes through and its confirmation text is listed." | src/tools.ts:128 | did steps 4 and 5 in the local app: "1 booked", one confirmation text; a second press said "Nothing queued."
- "No language model is used." | src/runtime.ts:150 | read the runtime: intents are regular expressions, and no file calls a model
- "**Account requests wait for the right ZIP code.**" | src/tools.ts:216 | step 3, and test "an account tool called before verification is denied by the runtime, not by the prompt" passes; three new calls each gave two more tries
- "**Some emergency phrases skip booking.**" | src/tools.ts:173 | sent "he drank bleach": not understood; "my neighbor's dog ate chocolate and is shaking": blocked as another client's records
- "**A booking made during an outage waits in a queue.**" | src/tools.ts:127 | steps 4 and 5; also took the waiting time by hand before the replay: 0 booked, 1 lost its slot, an apology text and a staff task
- "**An edited audit entry is found.**" | src/audit.ts:45 | pressed "Edit a past entry": the check failed at that entry; the chain has no outside anchor, read in the code
- "Someone able to rewrite the record could still hide a change." | src/audit.ts:24 | changed an entry and recomputed each hash after it: the check passed
- "The signature is checked before the agent runs." | test/server.test.ts:41 | pressed the three webhook buttons: accepted, rejected, repeated with 0 new turns
- "An owner with one pet gets that pet booked, even after naming another." | src/runtime.ts:11 | the owner of one pet asked for shots for another name and was offered a visit for their own pet

## Not run

- Dropping the least recently used clinic after 40: read in the code, not forced.

## Pictures

Pending. `docs/main.webp`: after Try it step 1. `docs/after.webp`: after step 5.

## Unsure

Nothing.
