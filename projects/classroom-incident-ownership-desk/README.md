# classroom-incident-ownership-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/classroom-incident-ownership-desk.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/classroom-incident-ownership-desk.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-blue.svg)](https://www.typescriptlang.org)
[![Jest](https://img.shields.io/badge/tests-jest-99425b.svg)](https://jestjs.io)

A small classroom lesson-submission service, built to show what owning a full-stack feature looks like after it ships: it has to survive bad school wifi, it pages when it breaks, someone has to find the cause and write it up, and the dead code gets deleted.

**Live:** see the link in the application. Synthetic data only.

## Try this (about three minutes)

1. **Ship.** Open the "1 Ship" tab. With "flaky wifi" on and release v142, press Submit: the response is lost, the client retries, and the answer is stored twice. Switch to v141 and submit again: the retry carries the same `Idempotency-Key` and the server returns the first write.
2. **Own.** Open "2 Own". The 5xx chart jumps at the v142 deploy and the 99.5% SLO pages about seven minutes later (multi-window burn rate). Press Investigate: the logs are grouped by release, district and key, and the cause is stated with its evidence. Press Draft postmortem for a blameless write-up. A model drafts it when one is reachable; the label says which, or says "template" when it is the built-in fallback.
3. **Delete.** Open "3 Delete". The sweep lists four unused symbols in a four-file codebase. Press Delete unused: they are removed, the sweep re-runs, and nothing is left.

## What is real and what is simulated

- Real: the Node.js HTTP server, the React app, idempotency handling, burn-rate maths, log grouping, the dead-code sweep and its deletions, the Jest tests.
- Simulated: the hour of production telemetry is generated from a fixed seed with one bad release. There is no AWS account behind the demo; the submission store is in memory, per visitor.

## Technical details

- `lib/sim.ts` seeded request log generator; `lib/slo.ts` burn rate and the 5 min / 15 min paging rule; `lib/diagnose.ts` log grouping and release correlation; `lib/store.ts` idempotent submission store; `lib/deadcode.ts` declaration and reference scan; `lib/postmortem.ts` model draft with labelled fallback.
- Node.js 20, plain `http` server, React 18 bundled with esbuild, TypeScript strict.
- Tests: `npm test` runs Jest (`tests/core.test.ts`); `npm run typecheck`; `npm run build`. CI: its own workflow, `classroom-incident-ownership-desk`.
- Health: `GET /health`. Port from `$PORT`. Optional `LLM_GATEWAY_URL` for the postmortem draft.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
