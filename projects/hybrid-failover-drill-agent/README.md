# Hybrid failover drill agent

A service runs on an on-prem Kubernetes site with a standby on AWS. Something goes wrong. A model reads the
signals and proposes what to do. Tested code decides which of those steps may run, and a person approves
before anything happens.

Live: https://hybrid-failover-drill-agent.demo.tanglement.ai

All data is synthetic and every run is simulated. No cloud account is touched.

## Try it (about 3 minutes)

1. "On-prem site loses power" is already selected. Press **Ask the agent for a plan**.
2. Read the proposal beside the gate's verdict on each step, then press **Approve and run**. You get the
   recovery time, the data-loss window and an audit log.
3. Pick **Outage while the database replica is behind**. The gate holds the failover, whatever the model says.
4. Pick **A log line tries to give the agent orders**. The injected text changes nothing.
5. Open **Edit the signals**, change `db_replica_lag_s`, and run again.
6. Look at **Infrastructure code** and **Eval**.

The label next to the proposal says what wrote it: a model (and which tier) or the runbook rules.

## Why it is built this way

A failover is hard to undo. A needless one, or one that promotes a stale database, does more harm than the
outage. So the model gets to read messy signals and suggest, and nothing else. Diagnosis, the data-loss limit,
prerequisites (a sealed Vault, configuration drift) and step order are plain code with tests.

## Technical details

- Python 3.11, FastAPI, one static page. `src/drill/gate.py` decides, `planner.py` calls the model,
  `scenarios.py` holds the labelled incidents.
- Model access: set `LLM_GATEWAY_URL` to any OpenAI-compatible gateway. Without it, or when the reply is not
  usable JSON, the runbook rules write the plan and the page says so.
- Run: `pip install -e '.[dev]' && uvicorn drill.api:app --port 8080`
- Test: `pytest -q`; eval: `python -m drill.evaluate` (exit 1 on any regression).
- The eval scores the gate against hand-written labels using a deliberately reckless plan. It does not score
  model quality.
- `deploy/`: Terraform for the EKS cluster and a PostgreSQL standby fed by logical replication, Ansible failover playbook, GitLab CI
  pipeline, Kubernetes manifest with Vault agent injection, Vault read policy, OpenTelemetry collector
  exporting to New Relic, and the runbook. The Terraform passes `terraform validate` and the playbook passes
  `ansible-playbook --syntax-check`; none of it has been applied to a real account. The pipeline file expects
  this folder to be its repository root.
- Drills are kept in memory (last 200). There is no login; the approver name is only recorded.
