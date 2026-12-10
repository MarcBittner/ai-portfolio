# Clearing platform failover drill

A broker-dealer clearing platform serves advisory firms from four AWS regions. You take a region down. A model
proposes how to recover, tested code decides which steps may run, a person approves, and a report shows what the
incident cost each firm's error budget.

Live: https://clearing-failover-drill.demo.tanglement.ai

All firms and data are fictional and every run is simulated. No cloud account is touched.

## Try it (about 3 minutes)

1. "US East goes dark during market hours" is already selected. Press **Ask the agent for a plan**.
2. Read the proposal beside the gate's verdict on each step, then press **Approve and run**. Traffic does not
   reopen until orders and cash are reconciled against the event log.
3. Read the **error budget report**: which firms are now over budget, and how the plan compares with doing
   nothing and with failing over without checks.
4. Press **Write the review** for the short executive summary.
5. Pick **Outage while the database replica is far behind**. The gate keeps the database where it is and goes
   read-only, because confirmed orders would be lost.
6. Pick **EU West outage**, change the failover target to a US region, and run it. Data residency blocks the move.
7. Look at **Infrastructure code** and **Eval**.

The label beside each piece of text says whether a model wrote it, and which one.

## Why it is built this way

On a platform that moves money, a fast failover that loses a confirmed trade is worse than a slower one. So the
model reads signals and writes, and code owns everything that has to be right: the data loss limit (5 seconds),
residency, capacity, step order, reconciliation and every number in the report. A review that quotes a number the
code did not compute, or leaves out the client impact, is thrown out. Each run leaves a hash-chained change record an auditor can check
(proposed, risk assessed, approved, executed, validated, closed).

## Run it

```bash
pip install -e '.[dev]'
uvicorn clearingdrill.api:app --port 8080
pytest -q && python -m clearingdrill.evaluate
```

## Technical details

- Python 3.11, FastAPI, one static page, no database.
- `src/clearingdrill/gate.py` decides; `budget.py` computes impact and budgets; `agent.py` holds both model jobs and
  their checks; `change.py` is the hash-chained record; `world.py` holds regions, firms and labelled incidents.
- Model access: set `LLM_GATEWAY_URL` to any OpenAI-compatible gateway. Without it, or when a reply is unusable,
  runbook rules and a template take over and the page says so.
- Error budget: 30-day window, `(100 - SLO) %` of 43,200 minutes. Impact is minutes weighted by the share of
  requests failing. The data loss limit, detection, approval and step durations are fixed assumptions in the code,
  not measurements. Reconciliation is a timed step in the drill; no ledger is actually compared.
- The eval scores the gate against hand-written labels using a reckless plan. It does not score model quality.
- The number check compares figures only. It does not catch a wrong sentence that uses a right number.
- `deploy/`: reference Terraform (Aurora global database, EKS in two regions) and an Argo CD ApplicationSet.
- The gate engine is shared with [region-failover-budget-drill](../region-failover-budget-drill/README.md).
