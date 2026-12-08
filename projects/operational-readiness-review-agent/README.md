# operational-readiness-review-agent

![incident replay tied to its readiness gap](docs/screenshot.png)

A readiness review for the internal services of a managed-Postgres platform. Pick a service and it scores 24 checks across observability, alerting, runbooks, capacity and graceful degradation, proposes SLIs and SLOs with an error-budget policy and burn-rate alert rules, links each gap to the past postmortems that hit the same gap, and shows which gaps keep repeating across the org. Replay an incident and the agent investigates it, then ties it back to the readiness gap behind it. Nothing changes until a person approves it.

**Live:** https://operational-readiness-review-agent.demo.tanglement.ai · six fictional services, twelve fictional postmortems, all telemetry generated; nothing touches a real system.

## Try this (about three minutes)

1. **Review.** A connection pooler is preloaded: ready with conditions, 88 of 100. Open the checklist: each check says why it passed or failed, and each evidence chip opens the exact part of the service description it read. Launch blockers are marked.
2. **Edge function runtime.** Pick it: not ready (no page on customer-visible failures, 83% peak utilisation). Approve `hold_launch`, `publish_slos` or `open_gap_tickets` on the Review tab; each is simulated and written to the audit log.
3. **Error budget.** The realtime fan-out service has used 175% of its 30-day availability budget, so the policy state is red: feature releases stop. Burn-rate rules for a vmalert-style rule file are generated.
4. **Gaps and patterns.** For each failed check, the postmortems that hit the same gap and their still-open action items. The repeat-failure table lists gaps that caused incidents in two or more services (alerts nobody acts on, missing circuit breakers, no tenant isolation) with the systemic fix.
5. **Incident replay.** "Sign-ins failing right after a release": the agent queries metrics, changes, dependencies, alert history and logs, tests six causes, picks the release, proposes the rollback, and says this is readiness gap DEG6 (rollback is manual), already marked partial, with the postmortem that covered it. Variant 1 plants a hostile log line; the guard blocks it.
6. **False alarm.** Pick the runtime CPU alert during a planned load test: no action is proposed.
7. **Scorecard.** Gap detection, postmortem linking, incident root cause, action, gap link and runbook per type, against a rule that goes by the alert name.

## Why it is built this way

- Code decides, the model phrases. Check statuses, scores, budgets, policy states and verdicts come from tested code. The model only writes a two-sentence summary, and its text is thrown away if it names a check id, service or number that is not in the facts.
- Error budgets are arithmetic. The target comes from the service tier, the budget from 30 days of good and total events, and the policy state from what is left (above 50% ship, 25 to 50% risky changes reviewed, below 25% fixes only, exhausted means a release freeze).
- Linking uses text only. Postmortems carry hand labels, but the linker never reads them; it ranks postmortems against each gap's description with BM25 and the eval scores it against the labels.
- Reads are free, changes are gated. Publishing SLOs, filing tickets, holding a launch, rolling back and the rest are proposals that wait for approval and are written to a hash-chained audit log.
- Every conclusion links to its evidence. Check results link to the dossier fragment they read; incident verdicts link to the tool results.
- Labelled model tier. When the shared gateway answers from its small CPU model the page says so; when it cannot answer, rules write the summary and the page says that.

## Run it locally

```bash
cd projects/operational-readiness-review-agent
pip install -e ".[dev]"
PYTHONPATH=src uvicorn orr.api:app --port 8080        # UI on http://127.0.0.1:8080
PYTHONPATH=src python -m orr.evaluate                  # tables, exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on model-written summaries. Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, BM25 (own implementation). No database; runs live in memory (60 kept). Container: non-root, read-only, `$PORT`, `GET /health`.
- **Dossiers** (`data.py`): per service, telemetry coverage, alerts with 30-day fired/actioned counts, runbooks as text, on-call, capacity, degradation controls, 30-day request counts. Evidence ids are `<service>/<field>` or `PM-nn` and resolve through `GET /api/evidence/...`.
- **Checklist** (`checks.py`): 24 checks, each pass, partial, fail or n/a (single-tenant). Area score is the share of points; overall is the mean of five areas. Blockers (symptom page, runbook coverage, headroom, timeouts and retries) failing means "not ready"; any other gap means "ready with conditions".
- **SLOs** (`slo.py`): targets 99.9% availability and 99% under the latency threshold for tier 1, 99.5% and 95% for tier 2. Burn-rate pairs 14.4x over 1h and 5m, 6x over 6h and 30m, 1x over 3d and 6h; thresholds are burn x (1 - target).
- **Linking** (`linking.py`): BM25 over postmortem title and text, minimum score 4.5, top 4. Repeat pattern: two or more linked postmortems across two or more services. The threshold was set on these 12 postmortems, so 100% precision and recall is a regression gate, not generalisation.
- **Incidents** (`incidents.py`): six scenarios, 45 per-minute points of error ratio, p99, utilisation and dependency errors, deploy, config and maintenance events, seeded from `(scenario, seed)`. The agent sees only tool output. Six weighted hypotheses; below 0.60, or within 0.20 of the runner-up, it pages a human. Scale-out is capped at the node quota.
- **Eval** (`evaluate.py`): 6 services, 24 seeded gaps, 12 postmortems, 30 incident cases (6 types x 5 variants). Gate: every seeded gap found and none invented, verdicts match, every evidence link resolves, linking at least 0.9, repeat patterns match, every incident class 100% on cause, action, gap link and runbook, false alarm proposes nothing, zero unapproved changes, audit chain intact, injected log line blocked. The data is generated by this repo; the alert-name baseline scores about 33% because two alert names cover six causes.
- **Model** (`llm.py`, `narrate.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`, 60 output tokens, incomplete sentences trimmed, identical prompts served from the gateway cache. Tiers `free` and `fallback` are shown with the gateway's label; `offline` counts as unavailable.
