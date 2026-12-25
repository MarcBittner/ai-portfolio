# Claims

Run locally: `npm ci`, `npm test` (7 tests pass), `node dist/src/server.js`, then `curl` on `/api/plan`. The Try it steps were also run on the live address with a headless Chromium.

## Claims checked

- "Rules give the verdict, not a model." | src/model.ts:62 | read model.ts; no model call in src/; posted each sample to /api/plan, local and live gave the same verdicts
- "The gates are plain arithmetic in src/model.ts, so the same plan and knobs give the same answer." | src/model.ts:62 | posted the three samples
- "The limit: the arithmetic rests on fixed figures, such as 600 streams per pod and 3 pods per node, that nobody measured here." | src/model.ts:16 | read the constants
- "Region loss is part of the size." | src/model.ts:39 | /api/plan launch-day: every region maxPods*600*0.85 covers its loss peak
- "With headroom ticked, each region's autoscaler maximum is high enough to hold its own peak plus its share of another region's peak at 85% load." | src/model.ts:46 | /api/plan launch-day; tests/core.test.ts passes
- "It fails when the box is off." | src/model.ts:73 | /api/plan cheap-two-zone (surviveRegionLoss false): region-loss blocked
- "The drain gate reads session length." | src/model.ts:80 | /api/plan cheap-two-zone: 30 s blocked
- "The grace period must cover the session length, capped at 600 seconds, and must not pass 900." | src/model.ts:80 | read the condition; samples run at 30 and 600
- "The ramp gate counts the wait for new pods." | src/model.ts:82 | tight-latency blocked at ramp 4000 and pod start 70, passes ramp at 800 and 25 (live page)
- "It adds 15 seconds of autoscaler sync to the pod start time and compares the streams arriving meanwhile with the smallest region's spare room." | src/model.ts:82 | read lines 91-94; detail text of the ramp gate
- "The knobs are range-checked on the server." | src/server.ts:30 | live page with p99 budget 10 showed "p99BudgetMs must be between 40 and 500"
- "A number outside its range is refused with a message." | src/server.ts:24 | same
- "Seven checks, each with pass or BLOCK and the reason" | src/model.ts:88 | counted seven gates in the reply
- "A 300 second simulation of streams rising while new pods start" | src/sim.ts:5 | read the default of 300 seconds
- "A Deployment, autoscaler, disruption budget and UDP load balancer for each region, a node pool command for the first region, and a metrics endpoint in TypeScript" | src/server.ts:61 | listed the file tabs on the live page

## Not run

- `docker build`: no Docker run here.
- Step 5 was checked by listing the file buttons and reading `src/emit.ts`; the YAML text was not read on screen.

## Pictures

Pending. A script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

Nothing.
