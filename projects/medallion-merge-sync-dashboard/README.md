# medallion-merge-sync-dashboard

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-strict-blue)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black)](https://nextjs.org/)

An internal business-intelligence dashboard pulls from several source systems that each export their own way. This demo shows the whole path in one small app: exports land in **bronze**, are merged through **silver** into **gold** with idempotent MERGE loads, are synced to a read-only read model, and are served to a Next.js page by typed tRPC. Replaying any export changes nothing. All data is invented and generated in code.

**Live:** https://medallion-merge-sync-dashboard-demo.tanglement.dev

## Try it (about three minutes)

1. Press *1. Load export 1*. Bronze, silver and gold fill and the dashboard appears.
2. Press *2. Load export 2*. It overlaps export 1: changed deals are updated, new ones inserted, one invalid row is quarantined and counted.
3. Press *3. Replay export 2*. Every table reports zero changes and the read model is untouched.
4. Set the data path to *live-shaped*, press *Reset*, load again. The numbers are identical because both paths run the same normalization.
5. Open *Tables, owners and decisions* and *The MERGE statements*.

## Why it is built this way

- Each table has exactly one owning source. The only cross-source table (gold) must point at a written decision, or the load refuses to run.
- Loads are MERGE on the natural key, newest `updated_at` wins, so a retry or a re-sent export is safe.
- The app reads only through one repository layer. Postgres (here a read-only in-memory stand-in) is written only by the sync.
- Routers are typed tRPC; every input and every raw source row is checked by Zod. Pure logic (filters, totals) lives apart from server code.
- No real or exported data anywhere; fixtures are generated.

## Technical details

- Stack: Next.js 15, React 19, tRPC 11, Zod 3, TypeScript strict, Jest.
- `lib/merge.ts` is the MERGE engine and also prints the equivalent BigQuery `MERGE` statement per table from `lib/governance.ts`. The demo executes the TypeScript equivalent; it does not call BigQuery.
- `lib/pipeline.ts` bronze load (keyed by batch and row hash), silver merges, gold rebuild and merge; `lib/sync.ts` read-model upsert; `lib/repository.ts` the single read path; `server/trpc.ts` the routers.
- `infra/terragrunt` holds an example Terraform module and Terragrunt unit for Cloud Run, a Cloud Run Job, BigQuery, Cloud SQL Postgres and least-privilege service accounts; `infra/github-actions/deploy.yml.example` is the deploy pipeline. They are examples and are not applied.
- State is in memory and resets on restart. `GET /health` returns 200.
- Run: `npm ci && npm test && npm run dev`.
