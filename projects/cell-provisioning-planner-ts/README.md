# cell-provisioning-planner-ts

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A change planner for a multi-tenant platform on AWS where groups of customers share one Aurora PostgreSQL cluster. That group is a **cell**. You declare the state you want; the planner works out what changes in each cell, checks whether the change is safe, shows which tenants each rollout wave touches, proposes a safer plan, and refuses to apply anything until a named person approves that exact plan. A language model writes the plain-language notes; it never decides whether a change is safe.

**Live:** https://cell-provisioning-planner-ts.demo.tanglement.ai. The fleet is synthetic and the apply is simulated. The whole planner (diff, checks, fixes, routing, approval, audit) is TypeScript on Node.

## Try it in three minutes

1. The page opens on **December release train**: seven cells in six AWS regions (including two GovCloud regions), three DR pairs, one staging cell, 29 tenants in a routing table, and a four-wave rollout. Press **Analyze**: the per-cell diff (live value to desired value), vCPU used against each cell's quota, tenants and traffic per wave against the 30% cap.
2. Open **Findings**. Five problems are raised, each with numbers computed from the document: a reader fleet asking for 104 vCPU against a quota of 96, a storage and router setting that the GovCloud partition does not offer, an Aurora engine upgrade that skips a major version, a change that would undo a manual hot fix, and both halves of a DR pair changing in the same wave. Each comes with a fix that was re-checked, and a diff; **Explain with model** puts it in plain words.
3. Open **Approve and apply**. Press *Apply as requested*: it is blocked. Then type an approver name, tick the box and apply the proposed plan: waves run in order and a hash-chained audit trail is written. Without a name the button stays off.
4. Press **Router bump, every cell at once**: a harmless-looking router release sent to all seven cells in one wave. The blast-radius check blocks it (100% of traffic and all 29 tenants against a 30% cap); the proposed plan is a staging canary plus waves of at most 30%, never both halves of a DR pair together.
5. Press **Small capacity nudge**: three small changes inside every limit. Expect no action.
6. Open **Tenant routing**: every tenant, its home cell, its failover cell, and the wave in which its cell changes, as requested and as proposed.
7. **Bring your change** takes your own YAML; **Eval** scores the checks against stored answer keys.

## Why it is built this way

- Code decides, the model narrates. The diff, vCPU arithmetic, partition rules, engine upgrade policy, DR-pair rule, blast radius and wave sequencing are plain tested functions. The model phrases facts that code computed, and its reply is shown only if every number in it appears in those facts. Otherwise a template is shown, and the label says so.
- Blast radius is a number per wave, and tenants are counted through the routing table, so "30% of traffic" is also "N tenants". Staging goes first, DR partners never change together, engine majors move one step at a time.
- A fix is only offered if it holds: it is applied to a copy, the document is checked again, and the fix must clear its finding without creating a new one.
- Approval covers a specific plan. The approval carries the hash of the proposed plan; if anything changed since it was reviewed, apply is refused.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/cell-provisioning-planner-ts
npm ci
npm test                 # builds, then node --test
npm run eval             # rewrites eval-report.md, exit 1 below the floors
npm start                # http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written notes.

## Technical details

- **Document.** One YAML file: `policy` (`max_wave_traffic` percent per wave, `max_major_step`), `cells` (region, tier, traffic share, `dr_pair`, `quota_vcpu`, `manual_overrides`, and the `live` state: Aurora PostgreSQL major version, router runtime, storage type, writer and reader instance groups, component versions, router replicas, backup), `routing` (tenant to home cell), `changes` (per cell, dotted-path overrides applied to live to give the desired state) and `rollout` (`all-at-once` or an ordered list of waves). Bad input is a 422 naming the problem. The built-in fleet and scenarios are in `scenarios/`.
- **Diff** (`src/model.ts`). Live and desired are flattened to dotted paths and compared; each difference is an operation of kind upgrade, component, capacity, scale or config. vCPU use is instance count times the instance class's vCPU from a small table.
- **Checks** (`src/checks.ts`), one per finding code: `QUOTA_EXCEEDED`, `PARTITION_MISMATCH` (storage type and router runtime per AWS partition, `aws` or `aws-us-gov`), `UPGRADE_SKEW` (more than the allowed major step, or a downgrade), `UNMANAGED_DRIFT` (a change touches a path listed in `manual_overrides`), `DR_PAIR_COLLISION` (both partners change in one wave), `BLAST_RADIUS` (traffic share of a wave above the cap; equal to the cap passes).
- **Fixes and sequencing** (`src/fixes.ts`). Quota: shrink the largest instance group by the excess. Partition: the portable value. Skew: one major now, the rest as a later change. Drift: keep the live value. Sequencing: staging first as the canary wave, then production cells largest first into the first wave that stays under the cap and does not hold their DR partner. Each fix is verified alone against the original document and all together.
- **Apply** (`src/engine.ts`). Needs a non-empty approver and the hash of the proposed plan (sha256 of the canonical change set and waves). `requested` with findings is refused with 409 whatever the approval; a stale hash is refused; otherwise it walks the waves, writes an approve entry, a wave-start (with tenant count), one entry per cell, a health gate and a completion entry, chained by sha256. Nothing is persisted and nothing real is touched. The unified diffs shown to the user are computed in the same file.
- **Model path** (`src/llm.ts`). One call per plan summary and per finding to `{LLM_GATEWAY_URL}/v1/chat/completions` with the visitor id forwarded; tier and label are shown. On a gateway error, an offline tier or an ungrounded reply the template is used.
- **Server** (`src/server.ts`). Node `http`, no framework; `GET /health`, `/api/scenarios`, `/api/scenario/:id`, `/api/eval` and `POST /api/review`, `/api/explain`, `/api/apply`. Bodies over 200 KB are refused with 413.
- **Eval** (`src/evaluate.ts`): three scenarios with stored answer keys of exact finding ids (cell included), nine expected findings across six codes, one no-action control. Precision, recall and F1 per code, fix verification, proposed plans that pass the checks, every proposed wave under the cap. The tests break a key and give the control a fault on purpose to prove the eval fails.
- **Limits.** The partition availability table (storage type, router runtime per partition) is a synthetic stand-in for a real per-region catalogue, and the instance table covers a few Graviton classes. Aurora, the routers and health gates are simulated; a production planner would drive Terraform or CDK and the AWS APIs, and this demo shows the decision logic only.
