# Claims

Run locally on 2026-12-24 with Node 22: `npm ci`, `npm run typecheck`, `npm test` (7 passed), `npm run build`, `npm start`. A second copy ran with `LLM_GATEWAY_URL` pointing at a local stub that returns any reply we choose.

- "All names, parcels and deeds are invented." | src/samples.ts:13 | read the samples; the page footer says the same
- "Each field passes." | src/check.ts:48 | did step 1 in the local app: six fields at 92%, status ready
- "The old owner stays on the list next to the new one." | src/store.ts:62 | did step 4 in the local app and read the tax roll row
- "**The model cannot change the tax roll.**" | src/store.ts:62 | sent eight chosen model replies, one asking for approval: the tax roll was the same afterwards; the owner is written in the approval function only
- "It returns six values, and only a person's approval writes a new owner." | src/types.ts:1 | read the parser: it keeps six named fields and ignores the rest
- "**An invented value is thrown away.**" | src/check.ts:55 | stub offered a new owner and a price that are not in the deed: both "Discarded"; stub offered the document number 2026-004702 as the price: kept at 70%
- "A real piece of text in the wrong field passes this test: a document number offered as the price was kept, at 70% confidence." | src/check.ts:64 | same run, sample 5: price 2026-004702, "Found by the model only."
- "**Disagreement goes to a clerk.**" | src/check.ts:61 | stub gave the seller as the new owner: 60%, status review; the same values from both readers give 99%
- "**Unclear fields block approval.**" | src/store.ts:54 | pressed approve on samples 2, 4 and 5 without checking: refused each time; approved sample 2 with another parcel's number: accepted, which is the stated limit
- "**A partial sale keeps the current owner.**" | src/check.ts:46 | step 4; changed the clean deed to say "a one-half interest in": status ready, no warning
- "A deed that said only "a one-half interest" was marked ready." | src/check.ts:46 | same run
- "An error, a wait of more than 60 seconds or a reply that is not JSON falls back to the rules." | src/store.ts:30 | stub answered HTTP 500 and then plain text: "Read by rules only" both times

## Not run

- Live address: this session's network refuses it. All Try it steps were done in a browser on the local build.
- A real model: the replies came from the stub.
- The 60 second wait: read in `src/llm.ts`, not waited for.

## Pictures

Pending. `docs/main.webp`: Try it step 2 before the correction. `docs/after.webp`: after step 4.

## Unsure

Nothing.
