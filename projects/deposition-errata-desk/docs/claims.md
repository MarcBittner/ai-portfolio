# Claims

Run locally on 2026-12-24 with Node 22: `npm install`, `npm run typecheck`, `npm test` (8 passed), `npm run build`, `npm start`.

- "The sample people, cases and transcripts are invented." | src/samples.ts:5 | read the two sample transcripts; the page footer says names, cases and transcripts are made up
- "It is refused, and the message names the two lines that still wait." | src/store.ts:154 | did step 3 in the local app: "2 change(s) still need a decision (14:4, 15:1)."
- "**The original words stay.**" | src/store.ts:93 | did steps 4 and 5: the old words stay beside the new ones; accepted two changes on line 14:4 one after the other: both stored, line text unchanged; the page picks the first accepted one, read in web/main.tsx:60
- "**A change classed as substantive needs a reason.**" | src/schema.ts:33 | did step 2 in the local app: refused, then filed with a reason; "xxxxxxxxxx" was accepted
- "**Typo or meaning is decided by simple rules.**" | src/classify.ts:9 | changed "loading desk" to "loading dock": filed as typo; test "spelling is a typo; a time, a negation or a rewrite is substantive" passes
- "**One change waits per line.**" | src/schema.ts:35 | sent six changes for line 15:1 at the same moment: one 201, five 409
- "**Certifying locks the transcript.**" | src/schema.ts:50 | did step 5 in the local app: refused; test "certify needs every change decided, then locks the record, trigger included" passes
- "After a demo reset or a restart, no transcript is certified." | src/app.ts:60 | read the routes: none clears the certified time; certifying twice answered 409

## Not run

- Restarting the live server: not done.

## Pictures

Pending. `docs/main.webp`: after Try it step 2. `docs/after.webp`: after step 5.

## Unsure

Nothing.
