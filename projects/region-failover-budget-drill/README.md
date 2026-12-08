# Region failover budget drill

A cloud identity service serves many tenants from four AWS regions. You break a region. A model proposes how to
recover, tested code decides which steps may run, a person approves, and a report shows what the incident cost
each tenant's error budget.

Live: https://region-failover-budget-drill.demo.tanglement.ai

All tenants and data are fictional and every run is simulated. No cloud account is touched.

## Try it (about 3 minutes)

1. "US East goes dark" is already selected. Press **Ask the agent for a plan**.
2. Read the proposal beside the gate's verdict on each step, then press **Approve and run**.
3. Read the **error budget report**: which tenants are now over budget, and how the plan compares with doing
   nothing and with failing over without checks.
4. Press **Write the review** for the short executive summary.
5. Pick **Outage while the database replica is far behind**. The gate keeps the database where it is.
6. Pick **EU West outage**, change the failover target to a US region, and run it. Data residency blocks the move.
7. Look at **Infrastructure code** and **Eval**.

The label beside each piece of text says whether a model wrote it, and which one.

## Why it is built this way

A region failover is hard to undo, and it is a leadership decision as much as a technical one. So the model reads
signals and writes, and code owns everything that has to be right: data loss limits, residency, capacity, step
order and every number in the report. A review that quotes a number the code did not compute is thrown out.
Each run leaves a change record (proposed, risk assessed, approved, executed, validated, closed).

## Run it

```bash
pip install -e '.[dev]'
uvicorn regiondrill.api:app --port 8080
pytest -q && python -m regiondrill.evaluate
```

## Technical details

- Python 3.11, FastAPI, one static page, no database.
- `src/regiondrill/gate.py` decides; `budget.py` computes impact and budgets; `agent.py` holds both model jobs and
  their checks; `change.py` is the hash-chained record; `world.py` holds regions, tenants and labelled incidents.
- Model access: set `LLM_GATEWAY_URL` to any OpenAI-compatible gateway. Without it, or when a reply is unusable,
  runbook rules and a template take over and the page says so.
- Budget: 30-day window, `(100 - SLO) %` of 43,200 minutes. Impact is minutes weighted by the share of requests
  failing. Detection, approval and step durations are fixed assumptions in `gate.py`, not measurements.
- The eval scores the gate against hand-written labels using a reckless plan. It does not score model quality.
- The number check compares figures only. It does not catch a wrong sentence that uses a right number.
- `deploy/`: reference Terraform (Aurora global database, EKS in two regions) and an Argo CD ApplicationSet.
