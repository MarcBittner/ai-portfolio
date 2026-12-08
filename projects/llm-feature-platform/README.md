# llm-feature-platform

A small platform for shipping an LLM feature to many customers safely. The feature is one people-software task: label an anonymous employee survey comment with a theme (workload, recognition, growth, manager, pay, other). Around it sit the three things a platform team owns: a versioned **prompt registry**, an **eval gate** that decides whether a new prompt may go to production, and **per-tenant cost metering** with budgets.

**Live:** https://llm-feature-platform.demo.tanglement.ai (always on; all data is made up).

## Try it in three minutes

1. **Good change.** In the registry, press *Run gate* on v2, then *Promote*. The gate shows accuracy, recall per theme and prompt cost against production. Tenants that follow production now use v2.
2. **Bad change.** Press *Run gate* on v3. It clears the accuracy floor overall but is blocked: the manager theme lost all its recall (and against v1 the prompt would also cost five times more). *Promote* is refused with the reasons.
3. **Edit a prompt.** Press "edit a copy" on any version, change a theme's keywords, save, run the gate. The result moves with the text.
4. **Tenant isolation.** Classify a sample comment as each tenant. One tenant is pinned to v1 and keeps it after the promotion; the others follow production.
5. **Metering.** Press *Replay a week of traffic*. One tenant passes 80% of its budget, the busiest one hits 100% and further calls are refused with a 429 while the others carry on.
6. **Tenant view.** Read usage with a tenant's key: only that tenant's numbers come back. The next tenant's numbers with the same key are refused.
7. **Live model.** Tick "use the live model" on a classification, or press *Spot-check on the live model* in a gate report. The page names the tier that answered. If the model's answer is not one of the themes, or the gateway is down, the offline model answers and the page says so.

## Why it is built this way

- **The gate runs the same code in CI and in the page.** `lfp-gate <prompt file>` prints the report and exits 1 when blocked, so a pull request that edits a prompt file can fail the build.
- **Promotion needs a gate report for the exact prompt text** against the current production version. Editing the text by one character, or promoting something else first, invalidates it.
- **The decision never depends on a model being up.** The offline reference model reads the theme definitions from the prompt text, so editing the prompt changes its behaviour. It is a keyword classifier, not a language model, and the page says so. The live model is a spot check next to it.
- **Cost is a per-call event.** Every call writes tenant, prompt version, tier, tokens and cost; the dashboards are SQL rollups over those events. A prompt change shows up as a cost change per tenant.

```bash
pip install -e ".[dev]"
lfp-gate src/feature_platform/prompts/comment-theme/v3.json   # exit 1, with reasons
pytest -q
uvicorn feature_platform.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page, SQLite in memory for the event table. State resets on restart. The image is non-root and listens on `$PORT`; `GET /health` returns 200. About 256 MB.
- `engine.py`: `Platform` holds versions, the production alias, per-tenant pins, gate reports and the event table. `gate()` checks the accuracy floor (0.80 on 30 labelled comments), the largest per-theme recall drop against production (limit 0.15) and prompt tokens against production (limit 2.5x). `promote()` requires a report whose hash matches the text and whose baseline is the current production.
- Metering: tokens are estimated at four characters each unless the gateway returns usage. Cost uses a fixed reference price ($3 per million input, $15 per million output tokens) whichever tier answered, so the figures are what the call would cost on a hosted model; actual spend here is zero. Budgets are monthly per tenant: 80% flags a warning, 100% refuses calls (HTTP 429) and counts them as throttled.
- Tenant keys on `/api/tenant/usage` are public demo values listed by `/api/tenant-keys`; they exist to show the isolation check, not as secrets.
- `llm.py`: classification through the shared gateway (`LLM_GATEWAY_URL`, OpenAI-compatible, `max_tokens` 8, temperature 0). Labels come back with `x_tier` and `x_label`.
- API: `GET /api/state`, `POST /api/versions`, `POST /api/versions/{v}/gate|promote|live-check`, `POST /api/classify`, `POST /api/tenants/{t}/pin`, `POST /api/simulate`, `GET /api/usage`, `GET /api/tenant/usage`, `POST /api/reset`.
- Limits: 30 labelled comments is a demo-sized set (v2 scores 1.00 on it, which a real set would not allow); the offline model is rule based; metering is in memory, with no export to a warehouse.
