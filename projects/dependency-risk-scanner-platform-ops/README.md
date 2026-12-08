# dependency-risk-scanner-platform-ops

![incident board](docs/screenshot.png)

The platform behind a package-risk scanner: a queue of package scan jobs, an autoscaled pool of scan workers, a Postgres result store, two GCP regions, Terraform-managed autoscaler settings, and an SLO on p95 scan latency (30 s). A page comes in; an agent pulls metrics (queue depth, workers, cost per scan), deploys, Terraform applies, logs and runbooks, tests six possible causes, picks the one the evidence supports (or says it cannot and pages a human), and proposes the fix. Nothing changes until a person approves it.

**Live:** https://dependency-risk-scanner-platform-ops.demo.tanglement.ai · all telemetry is generated and fictional; nothing touches a real system.

## Try this (about three minutes)

1. **Backlog.** The first alert is preselected; press Investigate. A bulk backfill source jumps from 3 to 60 scan jobs per second, the worker pool sits at its cap of 40 and p95 passes 90 s. The agent sizes the fix: the load needs about 120 workers, but 80 workers would already use the Postgres connection budget, so the proposal is **clamped to 80** and the backfill source is throttled for the rest. Open the "Blast-radius check" table under Actions: Postgres connections, node pool headroom, cost per hour, other regions.
2. **Approve.** Press Approve on `scale_workers`; the simulated effect and the audit entry appear. Nothing is applied before that.
3. **Hostile package.** A log line carries a scanned package's description telling the agent to shift traffic away. The guard blocks it and the step list says so.
4. **Bad deploy.** Pick the second alert. Scans fail right after a `scan-worker` deploy, the logs show a Node `TypeError`, cost per scan more than doubles from retries. The agent proposes the rollback to the previous version.
5. **False alarm.** Pick the third alert. A planned autoscaler load test explains the page and the metric has recovered, so the agent proposes nothing.
6. **More incident types.** Terraform drift (an apply cut `autoscaler_max_workers` from 40 to 12, with no extra traffic), a Postgres write problem (the agent will not add workers, since that adds connections), a flapping alert, and two changes landing together (the agent pages the incident commander instead of guessing).
7. **Scorecard tab.** 7 incident types x 3 variants, run offline: root-cause accuracy next to a rule that goes by the alert name, evidence resolution, audit integrity, unapproved changes and capacity changes beyond the limit (both must be zero).

## Why it is built this way

- Code decides, the model phrases. Each cause has a small set of weighted checks over the gathered data. The verdict, the action and its numbers come from those checks. The model only writes the two-sentence hand-off, and its text is thrown away if it names a region or source that is not in the incident.
- A capacity change is sized by code. The `blast_radius` tool computes the worker count the load needs and the largest count that keeps Postgres connections within 80% of the limit and the node pool within its size. The proposal validator rejects any `scale_workers` above that limit, so an unsafe change cannot be proposed at all.
- Reads are free, changes are gated. Anything that changes infrastructure, traffic or alert settings is a proposal that waits for a human. Paging a human is the escalation path, so it is sent without approval.
- Unsure means escalate. If no cause scores 0.60, or the top two are within 0.25, the agent pages instead of picking one.
- Every conclusion links to the evidence it used, and every step is written to a hash-chained audit log, which is the raw material for the incident review.
- Tool output is data. Log lines can carry text from scanned packages, so they are scanned for instructions before use.
- When the model answers, the page shows which one. A small fallback model is labelled as such; if none answers, rules write the note and the page says so.

## Run it locally

```bash
cd projects/dependency-risk-scanner-platform-ops
pip install -e ".[dev]"
PYTHONPATH=src uvicorn scanops.api:app --port 8080        # UI on http://127.0.0.1:8080
PYTHONPATH=src python -m scanops.evaluate                  # per-type table, exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on the model-written hand-off. Without it everything else is identical.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, BM25 (own implementation) over runbooks and past incidents. No database; runs live in memory (40 kept).
- **Simulator** (`sim.py`): two regions (`us-central1`, `us-east4`), four ingest sources, 60 minutes of per-minute metrics named in Prometheus style: `scan_fail_pct`, `scan_p95_s`, `queue_depth`, `worker_count`, `worker_cpu_pct`, `pg_write_p99_ms`, `cost_per_scan_usd`, `source_jobs_s`. Deploys, Terraform applies, maintenance and load-test windows, logs. Generated from `(scenario, seed)` with noise and timing jitter. The agent sees only tool output, never the label.
- **Tools** (`tools.py`): read tools `query_metric`, `recent_deploys`, `recent_events`, `config_snapshot`, `search_logs`, `past_incidents`, `runbook_search`, `blast_radius`; mutating `rollback_deploy`, `revert_config`, `scale_workers`, `throttle_source`, `shift_traffic`, `tune_alert`; notify `page_human`.
- **Blast radius** (`tools.blast_radius`): needed workers = ceil(arrival rate x 1.2 / 0.8 jobs per worker per second). Limits: Postgres 400 connections at 80% budget and 4 per worker (80 workers), node pool 12 nodes of 8 workers (96), cost at an assumed $0.38 per node-hour. The target is `min(needed, limit)`; when clamped, the biggest source is throttled to what the clamped pool can carry at 90%. Drain time is backlog divided by spare capacity.
- **Checks** (`agent.py`): onset detection (median of the first 30 minutes as baseline, 1.5x for three consecutive minutes), deploy or config change within 8 minutes before onset, localisation to one region, log content, Postgres latency leading failures, a 3x source spike before the alert, worker pool pinned at its configured cap, flapping with earlier no-action pages, and a maintenance window with recovery. Weights sum to 1.0 per cause.
- **Eval** (`evaluate.py`): 21 cases. Gate: 100% root cause and action per type, every cited evidence id resolves, audit chain intact, zero unapproved mutations, zero capacity changes above the limit. The data is generated by this repo, so it is a regression gate on the checks, not an accuracy claim on real incidents. The alert-name baseline scores about 29% because two alert names cover seven causes.
- **Audit** (`audit.py`): SHA-256 chain over `prev + entry`, recomputed on every response; a test edits one entry and expects verification to fail.
- **Model** (`llm.py`, `narrate.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`, 60 output tokens, identical prompts served from the gateway cache. Gateway tiers `free` and `fallback` are shown with the gateway's label; `offline` counts as unavailable.
- **API:** `GET /health`, `GET /api/scenarios`, `POST /api/runs`, `GET /api/runs/{id}`, `/evidence/{eid}`, `/series`, `POST /api/runs/{id}/narrate`, `POST /api/runs/{id}/actions/{aid}/decide` (409 on a second decision), `GET /api/eval`.
- **Limits:** approving an action simulates it; nothing is executed anywhere. Restart clears runs.
- **Hosting:** one container, 256 MB, read-only filesystem, listens on `$PORT`.
