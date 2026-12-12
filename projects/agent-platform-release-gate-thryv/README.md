# agent-platform-release-gate-thryv

The path from raw data to a released AI workflow on one small platform: a governed **data pipeline**, an **agentic triage workflow** that labels records with a versioned prompt and routes each to an owning team, an **eval gate** on every release (including a task-completion check on the workflow itself), **canary and rollback**, and **per-tenant cost metering**.

Variant of `llm-feature-platform` (left unchanged), reworked for a staff AI platform engineer role.

**Live:** https://agent-platform-release-gate-thryv.demo.tanglement.ai (always on; all data is made up).

## Why this fits an AI platform role

- **Agentic workflow:** a run is pipeline, classify, route, digest, with a trace and a task-completion score against labelled rows.
- **Data pipelines and governance:** schema, source allow-list, tenant access, de-duplication and PII masking, each with a named rejection reason.
- **Deployment lifecycle:** a release is gated, canaried on one tenant, promoted, and can be rolled back; every move is in the release log.
- **Quality standards:** accuracy floor, per-theme recall, prompt cost and workflow completion, run by the same code in CI (`aprg-gate`) and in the page.

## Try it in three minutes

0. **Data and agent.** Press *Show the pipeline result* (4 of 15 records rejected, 2 masked), then *Run the agent workflow*: on the production prompt only about two thirds of the rows reach the right owner.

1. **Good change.** In the registry, press *Run gate* on v2, then *Canary on delta-retail*, run the workflow again, then *Promote*; *Roll back* restores v1. The gate shows accuracy, recall per theme and prompt cost against production. Tenants that follow production now use v2.
2. **Bad change.** Press *Run gate* on v3. It clears the accuracy floor overall but is blocked: the manager theme lost all its recall (and against v1 the prompt would also cost five times more). *Promote* is refused with the reasons.
3. **Edit a prompt.** Press "edit a copy" on any version, change a theme's keywords, save, run the gate. The result moves with the text.
4. **Tenant isolation.** Classify a sample comment as each tenant. One tenant is pinned to v1 and keeps it after the promotion; the others follow production.
5. **Metering.** Press *Replay a week of traffic*. One tenant passes 80% of its budget, the busiest one hits 100% and further calls are refused with a 429 while the others carry on.
6. **Tenant view.** Read usage with a tenant's key: only that tenant's numbers come back. The next tenant's numbers with the same key are refused.
7. **Live model.** Tick "use the live model" on a classification, or press *Spot-check on the live model* in a gate report. The page names the tier that answered. If the model's answer is not one of the themes, or the gateway is down, the offline model answers and the page says so.

## Why it is built this way

- **The gate runs the same code in CI and in the page.** `aprg-gate <prompt file>` prints the report and exits 1 when blocked, so a pull request that edits a prompt file can fail the build.
- **Promotion needs a gate report for the exact prompt text** against the current production version. Editing the text by one character, or promoting something else first, invalidates it.
- **The decision never depends on a model being up.** The offline reference model reads the theme definitions from the prompt text, so editing the prompt changes its behaviour. It is a keyword classifier, not a language model, and the page says so. The live model is a spot check next to it.
- **Cost is a per-call event.** Every call writes tenant, prompt version, tier, tokens and cost; the dashboards are SQL rollups over those events. A prompt change shows up as a cost change per tenant.

```bash
pip install -e ".[dev]"
aprg-gate src/feature_platform/prompts/comment-theme/v3.json   # exit 1, with reasons
pytest -q
uvicorn feature_platform.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page, SQLite in memory for the event table. State resets on restart. The image is non-root and listens on `$PORT`; `GET /health` returns 200. About 256 MB.
- `engine.py`: `Platform` holds versions, the production alias, per-tenant pins, gate reports and the event table. `gate()` checks the accuracy floor (0.80 on 30 labelled comments), the largest per-theme recall drop against production (limit 0.15) and prompt tokens against production (limit 2.5x). `promote()` requires a report whose hash matches the text and whose baseline is the current production.
- Metering: tokens are estimated at four characters each unless the gateway returns usage. Cost uses a fixed reference price ($3 per million input, $15 per million output tokens) whichever tier answered, so the figures are what the call would cost on a hosted model; actual spend here is zero. Budgets are monthly per tenant: 80% flags a warning, 100% refuses calls (HTTP 429) and counts them as throttled.
- Tenant keys on `/api/tenant/usage` are public demo values listed by `/api/tenant-keys`; they exist to show the isolation check, not as secrets.
- `llm.py`: classification through the shared gateway (`LLM_GATEWAY_URL`, OpenAI-compatible, `max_tokens` 8, temperature 0). Labels come back with `x_tier` and `x_label`.
- API: `GET /api/pipeline`, `POST /api/workflow/run`, `POST /api/versions/{v}/canary/{tenant}`, `POST /api/rollback`, `GET /api/state`, `POST /api/versions`, `POST /api/versions/{v}/gate|promote|live-check`, `POST /api/classify`, `POST /api/tenants/{t}/pin`, `POST /api/simulate`, `GET /api/usage`, `GET /api/tenant/usage`, `POST /api/reset`.
- Limits: 30 labelled comments is a demo-sized set (v2 scores 1.00 on it, which a real set would not allow); the offline model is rule based; metering is in memory, with no export to a warehouse.
