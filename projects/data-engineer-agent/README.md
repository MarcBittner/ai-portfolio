# data-engineer-agent

An AI data engineer in miniature: it drafts data pipelines, spots broken loads, traces what they break downstream, and waits for a person before it touches customer data.

**Live:** https://data-engineer-agent-demo.tanglement.dev · all records are invented; source systems, scheduler and CRM are simulated.

## Try this (about three minutes)

1. **Press "Customer emails went blank".** The load finished "successfully", yet the checks find the blank emails and the lineage walk shows that the CRM sync, the revenue table and the churn features are exposed.
2. **As `operator`, pause the sync.** Then try to resume it as `admin`: the release gate refuses while the data still fails.
3. **As `admin`, re-read the batch, then resume.** The checks run again after every action.
4. **Ask for a pipeline** ("revenue and order count by plan"). The model drafts SQL; a guard and a dry run decide whether it may be offered, and a person decides whether it is created.
5. **Run the eval suite** at the bottom of the page.

## Why it is built this way

- **The model proposes, code decides.** Detection and lineage are SQL, so they give the same answer every time. The model drafts SQL, explains findings and, if you tick the box, plans the tool steps; every use of it is checked and traced, and runs as a background job. If it is slow or wrong, a rule plan or a reviewed template takes over and the page says so.
- **Writes need a role.** Agents can only read and propose. Each action names what it touches and who may approve it.
- **Quality is a gate.** Detection, impact, guardrails, approvals and repair are eval cases that run in CI.

## Technical details

- TypeScript on Node.js (REST API, `node:sqlite`), React front end bundled with esbuild.
- `src/observe.ts`: volume, schema-drift and null-rate checks against a 14-day baseline; downstream impact with a recursive SQL query over the lineage graph.
- `src/agent.ts`: plan, tool steps, proposals, approvals, the resume release gate. `src/guard.ts`: single read-only `SELECT`, table scope, no personal-data columns, dry run.
- `src/actions.ts`: idempotent reverse ETL upsert, batch reload, column-mapping backfill.
- `src/model.ts`: calls a model gateway (`LLM_GATEWAY_URL`), redacting emails and names; `src/trace.ts`: per-step latency, token estimate and cost at a reference price.
- Limits: the warehouse is an in-memory database per browser tab, 40 tabs at most; SQL guarding is a conservative filter, not a parser, and a production system would also use a read-only database role.

```
npm ci && npm run typecheck && npm run build && npm test && npm run eval && npm start
```
