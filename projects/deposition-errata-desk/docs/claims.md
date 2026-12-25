# Claims

Run locally on 2026-12-24 with Node 22: `npm install`, `npm run typecheck`, `npm test` (8 passed), `npm run build`, `npm start`.

- "All people, cases and transcripts are invented." | src/samples.ts:5 | read the two sample transcripts; the page footer says names, cases and transcripts are made up
- "It is refused, and the message names the two lines that still wait." | src/store.ts:154 | did step 3 in the local app: "2 change(s) still need a decision (14:4, 15:1)."
- "**The original words stay.**" | src/store.ts:93 | did steps 4 and 5: the old words stay beside the new ones; accepted two changes on line 14:4 one after the other: both stored, line text unchanged; the page picks the first accepted one, read in web/main.tsx:60
- "**A change of meaning needs a reason.**" | src/schema.ts:33 | did step 2 in the local app: refused, then filed with a reason; "xxxxxxxxxx" was accepted
- "**Typo or meaning is decided by simple rules.**" | src/classify.ts:9 | changed "loading desk" to "loading dock": filed as typo; test "spelling is a typo; a time, a negation or a rewrite is substantive" passes
- "**One change waits per line.**" | src/schema.ts:35 | sent six changes for line 15:1 at the same moment: one 201, five 409
- "**Certifying locks the transcript.**" | src/schema.ts:50 | did step 5 in the local app: refused; test "certify needs every change decided, then locks the record, trigger included" passes
- "The app has no button to reopen it." | src/app.ts:58 | read the routes: none clears the certified time; certifying twice answered 409
- "The demo reset and a restart bring back the sample data, uncertified." | src/app.ts:60 | certified a transcript and restarted the server: uncertified; certified it again and called the reset: uncertified
- "If fewer than three quarters of the words stay the same, the change counts as meaning." | src/classify.ts:15 | read in the code

## Not run

- Live address: this session's network refuses it. All Try it steps were done in a browser on the local build.

## Pictures

Pending. `docs/main.webp`: after Try it step 2. `docs/after.webp`: after step 5.

## Unsure

Nothing.
