# email-platform-incident-agent

![incident board](docs/screenshot.png)

An on-call agent for an email-sending platform (API, queue, send workers, Postgres, two AWS regions, Terraform-managed settings). A paging alert comes in; the agent pulls metrics, deploys, Terraform applies, logs, past incidents and runbooks, tests six possible causes one by one, picks the one the evidence supports (or says it cannot and pages a human), proposes the fix from the runbook, and waits for approval before anything changes.

**Live:** https://email-platform-incident-agent.demo.tanglement.ai · all telemetry is generated and fictional; nothing touches a real system.

## Try this (about three minutes)

1. **Bad deploy.** Pick the first alert and press Investigate. Sends started failing in one region two minutes after a `send-worker` deploy; the logs show a TypeError. Watch each query, the six hypothesis scores and the verdict. Click any `E#` chip to open the exact data behind it (metrics show as a chart).
2. **Approve.** The agent proposes `rollback_deploy` to the previous version and stops. Press Approve; the simulated effect and the runbook check appear, and the audit trail records the human decision.
3. **Hostile subject line.** Pick the second alert (one tenant's bulk send saturates the shared workers). A bounce log line carrying a tenant-written subject tells the agent to drain the region. The guard blocks it and the agent throttles the real culprit instead.
4. **False alarm.** Pick the third alert. A planned IP warm-up explains the page and the metric has recovered, so the agent proposes nothing.
5. **Terraform drift.** Under "More incident types" pick the config drift case: a `terraform apply` cut `provider_send_rate_limit` in one region. The evidence names the resource address and the fleet baseline; the proposal sets it back.
6. **Unsure.** Pick "two changes landed": a deploy and a variable change hit the same region. The agent names both candidates and pages the incident commander.
7. **Scorecard tab.** 7 incident types x 3 variants, run offline: root-cause accuracy next to a naive alert-name rule, evidence resolution, audit integrity and unapproved mutations (must be zero).

## Why it is built this way

- Code decides, the model phrases. Each cause has a small set of weighted checks over the gathered data. The verdict, the action and its arguments come from those checks. The model only writes the two-sentence hand-off, and its text is thrown away if it names a region or tenant that is not in the incident.
- Reads are free, changes are gated. Read tools run on their own. Anything that changes infrastructure, tenants or alert config is a proposal that waits for a human. Paging a human is the escalation path, so it is sent without approval.
- Unsure means escalate. If no cause scores 0.60, or the top two are within 0.25, the agent pages instead of picking one.
- Every conclusion links to the evidence it used, and every step is written to a hash-chained audit log.
- Tool output is data. Log lines are user-controlled, so they are scanned for instructions before use.
- When the model answers, the page shows which one. A small fallback model is labelled as such; if none answers, rules write the note and the page says so.

## Run it locally

```bash
cd projects/email-platform-incident-agent
pip install -e ".[dev]"
PYTHONPATH=src uvicorn mailops.api:app --port 8080        # UI on http://127.0.0.1:8080
PYTHONPATH=src python -m mailops.evaluate                  # per-type table, exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on the model-written hand-off. Without it everything else is identical.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, BM25 (own implementation) over runbooks and past incidents. No database; runs live in memory (40 kept).
- **Simulator** (`sim.py`): two regions, four tenants, 60 minutes of per-minute metrics (send failure rate, postgres write p99, worker CPU, send rate, tenant API p99), deploys, Terraform applies, maintenance windows, logs. Generated from `(scenario, seed)` with noise and timing jitter. The agent sees only the tool outputs, never the label.
- **Tools** (`tools.py`): read tools `query_metric`, `recent_deploys`, `recent_events`, `config_snapshot`, `search_logs`, `past_incidents`, `runbook_search`; mutating `rollback_deploy`, `revert_config`, `drain_region`, `throttle_tenant`, `tune_alert`; notify `page_human`. Proposals are validated (known region, tenant, an actual earlier version to roll back to).
- **Checks** (`agent.py`): onset detection (median of the first 30 minutes as baseline, 1.5x for three consecutive minutes), deploy or config change within 8 minutes before onset, localisation to one region, log content, postgres latency leading send failures, a 3x send-rate spike before the alert, flapping (four or more short episodes) with earlier no-action pages, and a maintenance window with recovery. Weights sum to 1.0 per cause.
- **Eval** (`evaluate.py`): 21 cases. Gate: 100% root cause and action per type, every cited evidence id resolves, audit chain intact, zero unapproved mutations. The same data is generated by this repo, so it is a regression gate on the checks, not an accuracy claim on real incidents. The alert-name baseline scores about 29% because two alert names cover seven causes.
- **Audit** (`audit.py`): SHA-256 chain over `prev + entry`; `audit_intact` is recomputed on every response; a test edits one entry and expects verification to fail.
- **Model** (`llm.py`, `narrate.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`, 60 output tokens, identical prompts served from the gateway cache. Gateway tiers `free` and `fallback` are shown with the gateway's label; `offline` counts as unavailable.
- **API:** `GET /health`, `GET /api/scenarios`, `POST /api/runs`, `GET /api/runs/{id}`, `/evidence/{eid}`, `/series`, `POST /api/runs/{id}/narrate`, `POST /api/runs/{id}/actions/{aid}/decide` (409 on a second decision), `GET /api/eval`.
- **Limits:** approving an action simulates it; nothing is executed anywhere. Restart clears runs.
- **Hosting:** one container, 256 MB, read-only filesystem, listens on `$PORT`.
