# julius-demo: a sandbox fleet for data-analysis sessions

A simulation, not real containers. Users upload a CSV, run Python and render a chart; every session is a sandbox started from a warm pool or cold-booted on a four-host fleet, reaped when idle, rate-limited per tenant, isolated by default-deny egress, and written to an append-only audit log. Constants are stated on screen: warm start 70 ms (claim 30 + network attach 40), cold boot 2.4 s (image pull 1.6 s, runtime 0.5 s, mount 0.3 s), 4 hosts, 3 tenants, warm pool target 20, idle reaper 10 min. Prices are invented. Names are invented.

## Three screens

1. **Fleet**: hosts and their warm pools (python-slim, python-gpu), a virtual clock, and scenario buttons: burst of 200 sessions, host failure, noisy tenant. First load shows a labelled "pre-run example (wp-004)" banner over a seeded run.
2. **Isolation**: tenant-pair matrix with default-deny egress, the NetworkPolicy and a Cilium-style FQDN policy rendered per tenant. Untick isolation and the cross-tenant cells turn red (LEAK). A probe checks any destination, and the node metadata address is blocked for everyone.
3. **Ops**: startup p50/p95 against a 150 ms target, error-budget burn, cost per 1k sessions with Spot and rightsize toggles, the audit log (who, what, tenant, host, decision) with filters, refusals per tenant from the token-bucket limiter, and Helm values and Terraform generated from the scenario config.

## Why this fits julius

The infrastructure role runs user code for a data-analyst product in managed remote container sandboxes, at a scale of about a million lines of code every 36 hours and hundreds of thousands of containers a month. The hard parts are the ones this demo exercises: start latency (warm pool versus cold boot, and what the queue does in a burst), tenant isolation that is checked rather than assumed, fair use so one tenant cannot starve the rest, an audit trail for every decision, SLOs with an error budget, and cost per unit of work (Spot, rightsizing). The Helm and Terraform tabs show the scenario as the config an engineer would review. Everything here is a model with stated constants; nothing is measured on real hosts, and the real system's numbers are not known to the author.

## Run

```bash
./run.sh setup && ./run.sh test && PORT=8071 ./run.sh serve
```

`GET /health` returns 200. Each browser gets its own simulated fleet (header `X-Cluster`); **Reset** restores the seeded run. Stack: Python 3.11, FastAPI, one static page, no database, 128 MB.

## How it works

- `sim.py`: the scheduler loop on a virtual clock: warm claim, cold boot through per-host boot lanes (queue wait is part of start time), reconciling warm pools to target, idle reaper, host failure and rescheduling, token bucket per tenant, egress rule, and an append-only audit list that every decision writes to.
- `metrics.py`: SLO from the start-event stream (refusals by the limiter are excluded and shown separately), cost model, scenarios with template narration (numbers are filled in from the run), policy YAML, Helm and Terraform export.
- `api.py`: JSON endpoints and the page.
