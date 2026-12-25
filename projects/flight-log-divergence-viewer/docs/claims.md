# Claims

- "Rules decide what diverged, and the model only words it." | src/app.ts:30 | the finding box was the same with no model and with a stub model; the model is asked only after a divergence is found
- "A note has to cite the id D1." | src/model.ts:12 | stub model replies: one citing F9 and saying 999 was rejected with both reasons; npm test rejects a note with no [D1]
- "A rejected note is shown with the reason." | src/app.ts:37 | stub model: Rules summary, "The model note was rejected: it ..." and See the rejected text
- "Detectors are scored on labelled flights." | src/evals.ts:11 | npm run eval: sustained 10/10 in four flight types (SHIP), single-sample 0/10 (BLOCK)
- "Each runs on 40 simulated flights and reads Ship if it judges each one right." | src/evals.ts:5 | SEEDS holds 10 and sim.ts has 4 scenarios
- "Four invented flights: three with a problem and one clean" | src/sim.ts:5 | pressed all four buttons in Chromium
- "Bad lines are skipped, and up to 20 problems are listed" | src/app.ts:63 | pasted 30 junk lines: 20 problem rows
- "For the first three, a shaded band shows what was commanded" | web/main.tsx:48 | read the code: the band is drawn for altitude, airspeed and heading only

## Not run
- The live address: this session's network does not allow it. The Try it steps were done in Chromium on a local build.
- A real model: none here. The note checks were run against a small stub endpoint.

## Pictures
Pending.

## Unsure
None.
