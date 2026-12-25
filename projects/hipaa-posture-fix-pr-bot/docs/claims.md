# Claims

- "The score reads 40." | src/rules.ts:110 | live page showed 40
- "The finding disappears and the score rises to 46." | src/server.ts:151 | live page after Approve and merge: 46
- "Code decides what is a finding and writes the fix." | src/fixes.ts:49 | npm test; node script: a jsonencode policy and a disabled detector raised no finding
- "A draft must pass the gate before the approve button appears." | public/app.js:72 | live bad proposal showed Gate failed; src/server.ts re-runs the gate on merge
- "No usage record, no guessed permissions." | src/server.ts:90 | live legacy_batch: exception request
- "The note is screened before it is shown." | src/llm.ts:44 | npm test; node script: a note saying "approves" passed
- "Failures: if the note call errors or takes over 50 seconds, you get the template note. A failed proposal opens no pull request." | src/llm.ts:22 | read the code; not forced
- "Use Node 20. On Node 22, npm test fails to find the tests." | package.json:9 | npm test on Node 22.22 failed with module not found; on Node 20.20 20 tests passed
- "Read the diff and the checks." | public/app.js:70 | live page

- "Eval: 19 labelled cases with near misses and an injected tag." | src/eval.ts:23 | npm run eval printed Cases: 19

- "Patient data is ranked first." | src/gap.ts:22 | live priorities list showed the three patient data items first; src/rules.ts reads the data tag of the resource

## Not run

- The 50 second timeout was not forced. No local run with a model.

## Pictures

pending

## Unsure

- none
