# Claims checked

- "The model is asked only for fields the rules left empty." | src/extract.ts:151 | live step 2: only storage temperature was asked
- "A model answer is kept only if its quote is in the sheet." | src/verify.ts:26 | live steps 2 and 3: kept, then rejected
- "The gate compares two rule versions field by field." | src/evalrun.ts:70 | live step 4: CAS 1 to 0.9 and purity 1 to 0.875 fail
- "A record without a valid CAS number on both sides is not merged automatically." | src/resolve.ts:60 | live Match tab: both no-CAS records went to review
- "Seven records are merged, three go to review and one has no match." | src/resolve.ts:1 | live Match tab
- "three versions" | src/extract.ts:5 | read VERSIONS
- "20 invented sheets" | src/docs.ts:1 | live eval note

## Not run

Every Try it step was run on the live address. npm ci and npm run eval were run; npm test passed 15 of 15 on Node 20. A model gateway was not run locally.

## Pictures

Pending.

## Unsure

Nothing.
