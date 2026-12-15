# capix-demo

Intent search over a **synthetic** private-company universe. A fund analyst types "cybersecurity companies that have raised a series A" and gets ranked companies. Every fact on a result carries the source it came from and that source's date. A criterion no source supports shows **not found**, and the company ranks lower. It is never guessed.

Independent portfolio demo built for Capix; not affiliated with Capix and not their product.

All data is synthetic: 40 invented companies in 6 sectors (website text), 8 invented investor-report pages, 60 invented job postings, a 20-row CRM CSV with blank stage and HQ columns, and 3 stale decoy companies with names close to real ones in the set. No real company, person or fund appears.

## Try it (about three minutes)

1. **Run the intent query.** Press *1*. Companies come back ranked, each with a one-line reason and chips for sector, latest round and (when asked) HQ or hiring. The parser line reads **Rules engine (no model)**: no model was called.
2. **Open a source.** Press *2*. The page a chip came from opens on the right with the exact snippet highlighted and its date.
3. **Find the honest gap.** Vantic Zero has no funding round in any source: its stage chip is a dashed *not found* and it sits below every fully supported company. Try the second suggested query ("... in New York"): Marrow Labs is Series A but no source states a headquarters, so it ranks lower instead of being guessed.
4. **Open a living profile.** Press *3*. Timeline of website changes, investor-report mentions and job postings; a freshness badge; confidence per field; and what changed since the last refresh.
5. **Enrich a CRM file.** Press *4*. Stage and HQ were blank in 20 rows. Fields with a source at 70% confidence or better are filled, each with its source and confidence. The rest (stale decoy namesakes, partial name matches, companies no source covers) wait in the review queue, where you can approve, correct or reject.
6. **Switch fund.** Press *5*. Fund B has its own 3-row watchlist, queue and audit log. Fund A's rows are not readable from Fund B. The *Audit log* tab shows the hash chain verifying.

## Why this fits Capix

Capix describes an AI sourcing copilot for finding companies and people: search by plain-English intent, "living profiles" that aggregate signals from company websites, investor reports and job postings, and enrichment of uploaded CRM records. This demo builds that loop end to end on synthetic data, in the role's stack (TypeScript, Next.js, React, secure per-tenant B2B APIs):

- **Intent in, verified criteria out.** The sentence becomes criteria (sector, latest round, city, hiring). Code verifies each criterion against sources; a model may only propose them.
- **Provenance everywhere.** Each chip, profile field and enriched CRM cell links to a source id, date and snippet. Older sources lose confidence.
- **Honest gaps.** "Not found" is a first-class result and affects ranking.
- **Decoys.** Similar names with stale data do not outrank the real company.
- **Tenant isolation and audit.** Funds are separated per request, and every action lands in a hash-chained log.

Not claimed: any Capix data, a real crawler, real investors, production scale, or Airflow/Dagster pipelines. Names, rounds and amounts are invented.

## Where AI is used

Nowhere on the guided path. Parsing the sentence is a **Rules engine (no model)**. An optional button, *Propose criteria with a model*, sends the sentence to the shared gateway (`LLM_GATEWAY_URL`) when one is configured; the reply is treated as untrusted: any criterion whose field or value the sources cannot verify is dropped and listed on the page, and a gateway error or timeout (8 s) falls straight back to the rules engine. Ranking, confidence, the review queue, isolation and the audit chain are tested code.

## Technical details

**Stack.** TypeScript (strict), Next.js 15 App Router (route handlers are the API), React 19, TanStack Query, Jest with SWC. One container (standalone Next output, Node 22, non-root), listens on `$PORT`, health at `GET /health`. No database and no external service; state is in memory per visitor session and resets on restart or with *Reset this session*.

**Layout.** `lib/universe.ts` generates the synthetic universe deterministically (no randomness). `lib/facts.ts` extracts facts (sector, headquarters, funding rounds, open roles) from source text with patterns, each with source id, date, character offsets and a confidence. `lib/retrieval.ts` is BM25 plus hashed trigram embeddings fused with reciprocal rank fusion, used as a tie-breaker over source paragraphs. `lib/intent.ts` holds the rules parser and the model-proposal verifier. `lib/search.ts` ranks. `lib/profile.ts` builds timelines and diffs. `lib/crm.ts` parses and enriches CSVs. `lib/store.ts` is the review queue and the append-only audit log. `lib/state.ts` scopes everything by fund (`x-tenant`) and visitor (`x-session`).

**Ranking.** A criterion is *supported* (a source states it), *contradicted* (a source states something else, so the company is excluded) or *not found*. Companies with every criterion supported rank first, then by score: supported fraction, with sources older than 13 months counting 0.7, plus a small retrieval bonus. "Raised a series A" means the latest round found is a Series A.

**Confidence.** Website 0.92, investor report 0.88, job posting 0.80; sources older than 13 months are multiplied by 0.55; two sources agreeing add 0.05; a partial company-name match multiplies by 0.75 in CRM enrichment. Below 0.70 a field goes to review.

**Audit.** Each entry hashes the previous one (SHA-256 over a canonical encoding); `GET /api/audit` recomputes the chain and reports `chain_ok`. Tenant selection by header stands in for real authentication.

**API.** `GET /health`, `/api/bundle`, `/api/search?q=&mode=rules|model`, `/api/company/{id}`, `/api/source/{id}`, `/api/crm`, `/api/queue`, `/api/audit`; `POST /api/crm`, `/api/review`, `/api/reset`.

**Run it.**

```bash
cd projects/capix-demo
npm ci
npm run dev
npm test
npm run lint
npm run build && node .next/standalone/server.js
```

**Limits.** Facts are extracted with patterns tuned to the synthetic page templates, so this shows the method, not extraction accuracy on real pages. Company-name matching is exact or token-subset, not a real entity resolver.
