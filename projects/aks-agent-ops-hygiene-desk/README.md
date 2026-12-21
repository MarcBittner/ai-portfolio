# AKS agent ops and hygiene desk

A small operations desk for a platform that runs AI agents on Kubernetes (AKS). It answers three questions an operations engineer gets asked every week:

1. **Is the platform reliable, and if a node drains tonight, does it come back?** A scorecard per workload, worst first, built from error-budget burn, recoverability gaps (single replica, no disruption budget, no probes, no rollback revision, memory near the limit) and recent deploy failures.
2. **What is going wrong that has not paged anyone yet?** Trend checks on error rate, latency, memory and token use. Each warning names why it matters, what to do, and shows the Azure Log Analytics (KQL) query that would build the panel.
3. **What has to be patched, rotated or upgraded, and by when?** CVEs against severity deadlines, secrets against rotation age, AKS and certificate maintenance windows, and dependency drift, merged into one dated plan. A slider moves time forward and shows what turns overdue if nothing is done.

All data is synthetic and fixed, so every visit shows the same picture.

## Try it (about 3 minutes)

1. **Reliability tab.** The red `summarizer-agent` row shows a 2.7x burn rate, nine restarts and a failing rollout. The red `scheduler-agent` row has a low burn rate but is one pod with no probes and no rollback: healthy today, not recoverable.
2. **Observability tab.** `summarizer-agent` warns on error trend, latency and memory before any alert threshold is crossed. The fleet-wide warning shows token use reaching the provider quota in about a month.
3. **Hygiene tab.** Drag the slider to 30 days. CVEs overdue go from 2 to 4 and secrets overdue from 1 to 3; the plan re-orders itself.

## Run it

```
pip install -e ".[dev]"
PYTHONPATH=src uvicorn opsdesk.api:app --port 8080
```

## Technical details

- FastAPI, one small package in `src/opsdesk`: `fleet.py` (fixed state and 14-day series), `reliability.py`, `observability.py`, `hygiene.py`, `api.py`, one static page.
- Burn rate is error percent over the budget percent (`100 - SLO`); a workload score subtracts burn, 10 points per recoverability gap and a share of the deploy failure rate.
- Trend warnings use a least-squares fit over the 14 daily points; the quota warning extrapolates the fleet-wide token total to the limit.
- Deadlines: critical 7 days, high 30, medium 90, low 180. Secrets rotate by their own maximum age. "Due soon" is 7 days (14 for secrets).
- Endpoints: `/health`, `/api/reliability`, `/api/observability`, `/api/hygiene?day=N`, `/api/workloads/{id}`.
- No model is called; the desk is deterministic on purpose, so what it says can be checked against the data.
