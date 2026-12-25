# Claims checked

- "Code finds the drift and builds the repair." | src/reconcile.ts:60 | `node --test`; browser walk
- "A model sentence is checked for numbers." | src/explain.ts:44 | `npm test` with Node 20
- "Each run of the digits 0 to 9 in it must appear in the finding's facts or evidence, or a template is shown." | src/explain.ts:44 | `npm test` with Node 20
- "An unfamiliar note can go to the model." | src/pipeline.ts:35 | `npm test`; no gateway configured
- "Some findings are left to a person." | src/reconcile.ts:21 | `npm test`; browser walk
- "Use Node 20." | Dockerfile:1 | `npm test` passed 12 of 12 on Node 20 and failed on Node 22
- "Then open port 8080." | src/server.ts:80 | `npm start`
- "A blocked channel answers with status 429, and the push tries again 1, 3 and 7 simulated seconds after the first call." | src/sim.ts:32 | `npm test`
- "`npm run eval` fails if a case is wrong or fewer than 108 pass." | eval-baseline.json:1 | `npm run eval`: 108 of 108
- "State: held in memory per browser and dropped after 30 minutes without use, or sooner when many browsers are connected." | src/server.ts:21 | read

## Not run
- The Try it steps on a live address: the project has none (its catalog entry has no address and the usual hostnames answer 404). They were run against a local build.
- The model against a real gateway: none configured.
- The Dockerfile: no Docker daemon.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp later.

## Unsure
None.
