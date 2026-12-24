# Claims

Run on a local copy with a scripted Chromium, and with direct GraphQL calls. This machine has Node 22. The Dockerfile uses Node 20.

- "A wave waits for the one before it." | src/engine.ts:75, src/engine.ts:77 | Cohort first: WAVE_ORDER. Everyone while one clinic was at 3.2%: WAVE_UNHEALTHY. For the limit, BACKFILL on the cohort with its sick clinic went through.
- "The last phase waits for the whole fleet and is not undone." | src/engine.ts:81, src/engine.ts:96 | CONTRACT on the canary too early: CONTRACT_BEFORE_BACKFILL. Rollback on M-015: IRREVERSIBLE. For the limit, rolled the canary back one phase after the cohort had finished it: accepted.
- "CONTRACT drops old data or tightens a column, so it is refused until the clinics have all finished BACKFILL, and it has no rollback." | src/engine.ts:81, src/domain.ts:65 | Same runs. For M-015 the phase sets a column to NOT NULL.
- "A tenant caller sees one clinic." | src/resolvers.ts:40, src/resolvers.ts:28, src/session.ts:13 | Switched lane: one clinic, and a wave gave FORBIDDEN_LANE. A call with no lane header was treated as the platform.
- "Most change check rules are read from the documents on screen." | src/engine.ts:37, src/resolvers.ts:57 | Tenant lane blocked, then clear with RFC-012, also clear with RFC-009, blocked with RFC-999.
- "The change check trusts the lane typed in the form." | src/resolvers.ts:84 | As a tenant caller, sent the form with the platform lane: CLEAR.


## Not run

- The live address: this network refuses it, so the steps were done on a local copy.
- `docker build`: no Docker service here. The commands under Run it were run instead.
- Node 20: only Node 22 was available here.

## Pictures

- `docs/main.webp` and `docs/after.webp` are linked and still to be made.

## Unsure

- `package.json` says UNLICENSED. The badge follows the LICENSE file.
