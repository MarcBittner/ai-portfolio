# Claims

- "It returns probe ids in order and, when you open a finding, a short note." | src/planner.ts:30 | live run: model ordered 10 of 11; finding note requested on click
- "Ids missing from its answer are added." | src/planner.ts:35 | npm test ranking case
- "A note outside 20 to 360 characters is replaced by a template." | src/remediation.ts:27 | live page: a note saying critical for a High finding was rejected
- "Cloud reads and their re-tests run without asking, including a read of a stored file as an anonymous visitor." | src/run.ts:74 | live trace V1 to V4 ran before the first approval box
- "Approving a probe also covers its re-test." | src/run.ts:176 | read evaluate
- "It checks the host, the HTTP method, a budget of 80 calls and the kill switch before a call reaches the simulated shop." | src/guard.ts:11 | npm test guard cases
- "The model is given no tool." | src/llm.ts:5 | read the request body: messages only
- "Most send a different request; the debug page is read again with a stricter test." | src/checks.ts:66 | read each verify
- "With the re-test on, you get ten confirmed findings and four dropped candidates, such as a bucket that holds only images." | src/ground-truth.ts:6 | live run: 10 confirmed, 4 dropped
- "The hand labels cover ten real flaws and four decoys in this one simulated shop, written alongside it." | src/ground-truth.ts:5 | npm run eval
- "An idle run is dropped after thirty minutes." | src/server.ts:20 | read current

## Not run
- The reload behaviour was read from public/app.js, not tried.

## Pictures
pending

## Unsure
none
