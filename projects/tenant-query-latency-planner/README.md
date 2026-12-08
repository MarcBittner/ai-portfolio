# tenant-query-latency-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A planner for a shared pool of query workers that serves many customers ("tenants") at once. Each tenant has a latency target for its slowest 1% of queries (p99) that depends on its tier. When one tenant floods the pool, as an AI agent fanning out queries can, everyone else's queries queue behind it. This tool finds the cheapest change that puts every tenant back inside target, checks it with a separate simulation, shows the Kubernetes-style pool config and Terraform diff, and waits for a person to approve. A language model writes the change request. It never makes the call.

**Live:** https://tenant-query-latency-planner.demo.tanglement.ai. All load is synthetic and nothing touches a cluster.

## Try it in three minutes

1. Press **Quiet Tuesday**. Every tenant is inside target, so the plan is to change nothing.
2. Press **An AI agent fans out**. The agent tenant jumps to 14x its normal rate and the shared pool is overloaded for everyone. The plan gives each tenant its own workers and caps the agent at 1.5x its baseline. Gold and silver tenants end up well inside target. Open **2. Change artefacts** for the pool config and Terraform diff.
3. Back on **1. Plan**, press **Verify by simulation**. A separate discrete-event simulator replays the chosen layout; its p99 numbers sit at or below the formula's.
4. Press **Slow dashboards go viral** and **Quarter-end growth**. Here the cheapest fix is to add workers, not to isolate anyone. The list of rejected options says why quotas did not fit.
5. Press **Region failover: half the capacity**. Not everyone can be served. The plan protects gold, then silver, and says which bronze tenant will miss. In **3. Approval and audit**, approving without a written reason is refused.
6. Press **Gold tenant alone exceeds the budget**. The plan reports that no layout within budget works instead of pretending.
7. Open **Eval** for 120 generated tenant mixes, or paste your own under **Bring your own scenario**.

## Why it is built this way

- Code decides, the model narrates. The layout comes from queueing maths and a search over options; the model only phrases the change request, and its text is shown only if every number in it appears in the computed facts. Otherwise a template is shown and the label says so.
- Cheapest first. The search tries, in order: keep the shared pool, per-tenant quotas, add workers, quotas plus workers, quotas plus a burst cap. Capping rejects real traffic, so it comes last.
- Honest when it cannot win. If the budget is too small the plan protects higher tiers first, names who misses, and the approval gate asks for a reason.
- A second opinion. The formulas are checked against a simulator that shares no code with them. The eval counts a "false pass" whenever the planner called a tenant safe and the simulation disagreed.
- Nothing is applied without approval, and approve and apply are separate hash-chained audit entries.

## Run it

```bash
cd projects/tenant-query-latency-planner
pip install -e ".[dev]"
uvicorn tqlp.api:app --port 8040      # open http://127.0.0.1:8040
pytest -q
python -m tqlp.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written change requests.

## Technical details

- Python 3.11, FastAPI, no database; sessions are in memory (200 kept, LRU). Container listens on `$PORT`, `GET /health`, about 192 MB.
- `model.py`: Erlang C for M/M/c pools. p99 latency = p99 wait + p99 service (exponential), a conservative bound on the true p99 of the sum. The shared pool uses the mixed arrival rate and mean service time; isolated pools are computed per tenant. `simulate` is a heap-based FIFO discrete-event simulator with Poisson arrivals and exponential service.
- `planner.py`: the option ladder above. Per-tenant worker need is the smallest `c` meeting the tier target. Burst cap is 1.5x the tenant's baseline qps. The degraded mode fills the budget in tier order.
- `llm.py`: gateway call with a 60-token cap; the reply is rejected if it states a number not in the facts. 429 is retried once; any failure falls back to the template.
- `evaluate.py`: 120 seeded random tenant mixes. Metrics: false pass rate (planner says safe, simulation says not), feasible-solved rate (a quota layout fits the budget, checked independently, and the planner did not give up), budget respected. Floors are in the report.
- Targets: gold 2500 ms, silver 4000 ms, bronze 9000 ms p99. The Kubernetes config and Terraform text are illustrative and never applied.
- Limits: steady-state queueing, no priority classes inside a pool, no cache effects.
