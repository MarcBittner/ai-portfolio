# tenant-change-gate

A multi-tenant platform change gate: schema migrations roll out to tenants in safe waves, and every change, from an engineer or a coding agent, is checked against rules that live in RFCs, runbooks and skills. Built with NestJS and GraphQL on synthetic data.

Live demo: https://tenant-change-gate-demo.tanglement.ai

Independent portfolio demo; no real tenant, patient or company data is used and no AI model is called on the guided path.

## What it shows

One platform serves six tenants (clinics). The problems it works on:

- **Rollout safety.** Migration M-014 splits a phone column into a contact table in three phases (expand, backfill, contract) across three waves (canary, cohort, everyone). The server refuses a wave that starts before the earlier wave finished the phase, refuses to move on while a tenant in the previous wave is over a 1% error rate (until runbook RB-08 drains it), refuses the irreversible contract phase until every tenant has backfilled, and refuses rollback after contract.
- **Tenant lane vs platform lane.** Each GraphQL call carries a lane and a tenant. A tenant-lane caller sees only its own tenant and cannot advance a rollout. A platform-lane caller sees all tenants.
- **Knowledge as data.** RFCs, runbooks and skills are registry documents. Each holds an `agentContext` block of machine-readable rules (condition, required evidence, severity). The change check reads those rules, so what a human reads and what an agent is held to are the same text: tenant-lane edits to a platform module need an RFC, permission changes need an RFC, contract migrations need a runbook, and changing a platform module without updating its skill is a warning.

## Guided path

1. Rollout board: press "Run EXPAND on cohort" first (refused), then canary, cohort, then everyone (held by Pinecrest's 3.2% error rate), run RB-08, retry. Try canary CONTRACT early, and a rollback of M-015's contracted canary.
2. Switch to the tenant lane at the top and see the same board scoped to one tenant.
3. Change check: tenant lane on `tenant-context` is blocked; add `RFC-012` and it clears.
4. Rules and docs: the `agentContext` of each document.

## Technical details

- NestJS 10 with schema-first GraphQL (Apollo driver), TypeScript, in-memory state per `x-session` header (capped at 300 sessions, reset button in the UI).
- `src/engine.ts` holds the rollout invariants and the generic rule evaluator; `src/domain.ts` holds the seed data and the rule documents; `src/resolvers.ts` enforces lane checks.
- Tests (`npm test`, jest + supertest) cover wave order, health hold and runbook, early contract, irreversible rollback, lane scoping, session isolation and the document-driven rules.
- Run locally: `npm ci && npm run build && npm start` (port 8080).
