# bulk-records-deid-ingest-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-strict-blue)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black)](https://nextjs.org/)

A company hands over years of raw records. This desk takes them in chunk by chunk, strips personal information **before anything is stored**, keeps the result in a typed data model that stays fast, and lets a reviewer read only what has passed a gate. If the worker dies halfway, the run resumes where it stopped and ends with exactly the result an uninterrupted run would have. All records are invented.

**Live:** https://bulk-records-deid-ingest-desk-demo.tanglement.dev

## Try it (about three minutes)

1. **Ingest.** Press *1. Ingest 60,000 raw rows*. Twelve chunks of 5,000 are validated, scrubbed and committed. Rows with no id or an impossible birth date are quarantined with a reason; repeated ids are dropped.
2. **Crash it.** Press *2. Same, but the worker dies at chunk 7*, then *3. Resume*. The attempts table shows two attempts, and *Same as an uninterrupted pass* says yes.
3. **Check the scrubbing.** Open *De-identify*. The gate compares the stored rows against the identifiers planted in each raw row: zero survive. Press the model button for a second opinion from a language model (labelled when a small fallback model answers).
4. **Break it.** Press *4. Break it*. One detector (first names after "Spoke with") is switched off, nicknames leak into storage, the gate blocks the run and nothing can be released.
5. **Data model.** Open *Data model* for the schema and a measured index-versus-scan comparison on your run.
6. **Review room.** Run step 1 again, then *Release*. Read as a lab with no grant (403), have an analyst grant access, read the scrubbed rows, ask for the raw layer (403). Every attempt is in the hash-chained audit log; *Tamper* edits a copy and shows the chain break.

## Why it is built this way

- **Nothing raw is ever stored.** The raw rows exist only inside a chunk while it is processed.
- **A chunk commits whole or not at all.** A crash cannot leave half a chunk behind, so resuming is just "start at the next chunk".
- **The gate checks against the truth, not against itself.** Each synthetic row records which identifiers were planted, so a detector that misses one is caught.
- **Tokens, not blanks.** Identifiers become keyed HMAC tokens, so the same person maps to the same token and joins still work. Dates become years and zips become three digits.
- **The model is a spot check.** The code gate decides; a language model only offers a second opinion.

## Run it

```bash
cd projects/bulk-records-deid-ingest-desk
npm ci
npm run dev          # http://localhost:3000
npm test && npm run typecheck
npm run build && node .next/standalone/server.js
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to enable the model spot check.

---

## Technical details

**Stack.** TypeScript (strict), Next.js 15 App Router (route handlers are the API), React 19, Jest. One container (standalone output, Node 22) on `$PORT`, health at `GET /health`.

**Layout.** `lib/gen.ts` deterministic synthetic raw rows per chunk (seeded, so any chunk can be re-derived). `lib/deid.ts` seven detectors (ssn, email, phone, dob, address, name, cue_name), HMAC tokenization, generalization and the ground-truth leak check. `lib/pipeline.ts` chunk loop, atomic commit, quarantine, idempotent dedupe on `record_id`, resume, PII gate and release. `lib/model.ts` schema and the index-versus-scan timing. `lib/access.ts` roles, grants and the denied raw layer. `lib/audit.ts` hash-chained log. `lib/llm.ts` the optional gateway call.

**API.** `GET /health`, `/api/state`, `/api/model`, `/api/audit`, `/api/rows?role=&who=&layer=`; `POST /api/run` (`start`, `resume`, `release`), `/api/rows` (grant), `/api/audit` (tamper a copy), `/api/spotcheck`.

**Limits.** State is in memory in one shared workspace and resets on restart; rows are capped at 120,000 to fit a 256 MB container, so this shows the method, not terabyte throughput. The tables follow the Postgres schema shown in the app, but run as in-memory structures: the index timing is that structure's, not a Postgres plan. Detectors are tuned to the synthetic formats. Roles come from query parameters and stand in for real authentication.
