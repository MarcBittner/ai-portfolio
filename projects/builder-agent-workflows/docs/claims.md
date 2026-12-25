# Claims checked

- "A workflow is a list of steps in one file." | src/workflows.ts:28 | `npm test` (7 passed); read engine drive(): ready steps run in Promise.all, and the two planning steps ran in the app
- "A timeout and a bad change are handled differently." | src/engine.ts:241 | app: outage gave four tries then dead letter; bad change gave one try then rolled back
- "A repeated request key returns the first run." | src/engine.ts:117 | app: Start run twice with demo-1 showed "already used"; script: after 45 more runs the old key started a new run
- "The approval stop lives in the engine." | src/engine.ts:208 | app: run stopped before Merge to main; script: approve on a finished run threw "this run is not waiting for approval"
- "Press **Approve**. The run succeeds and the merge step reads "pipeline 52 min to 27 min"." | src/workflows.ts:98 | Try it in Chromium, locally and on the live address
- "After four tries the test step fails and the run moves to dead letter." | src/engine.ts:69 | same run: "Run tests" showed 4 tries
- "The canary error rate is 4.8% against a limit of 1%, so the run is rolled back." | src/workflows.ts:117 | same run: run-6 rolled back

## Not run
- The Docker image: no Docker daemon in this session.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp later.

## Unsure
None.
