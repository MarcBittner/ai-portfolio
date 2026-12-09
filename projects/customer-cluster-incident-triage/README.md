# customer-cluster-incident-triage

![Alert to verified diagnosis for single-tenant customer clusters](docs/screenshot.png)

An on-call engineer for single-tenant customer clusters gets an alert and a pile of evidence from one environment: pod states, events, node conditions, a Terraform plan. This page takes one alert at a time and produces one diagnosis: the cause, the customer environment, the severity (which depends on the customer's SLA tier), the runbook action and the signals that justify it. A model proposes the diagnosis; code re-derives every field from the evidence and rejects a proposal that disagrees. Paging is simulated.

**Live:** https://customer-cluster-incident-triage.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **API pods restarting.** Press "Run it": memory limit exceeded in an enterprise environment, so p2 with the Helm-values runbook. Press "Page and open runbook (simulated)".
2. **Terraform plan.** A planned destroy of a database is p1 and the action is to block the apply, not to fix anything in the cluster.
3. **Node not ready and image pull failure.** Same engine, different causes; the standard-tier environment gets p3, the enterprise one p2.
4. **Alert that already cleared.** No page: nothing in the evidence shows a fault.
5. **Bad proposals.** Six wrong diagnoses (wrong cause, wrong customer, invented log line, a downgraded destroy, the wrong runbook, ignoring the SLA tier). Each is rejected with the reason.

## Why it is built this way

- In single-tenant operations the costly mistakes are acting on the wrong customer's environment and under-rating a contractual SLA; both are checked in code.
- Every cited signal id is checked against the alert, so a model cannot cite evidence that does not exist.
- Terraform destroy on a stateful resource is p1 regardless of tier; the runbook is to stop the apply.

## Run it locally

```bash
cd projects/customer-cluster-incident-triage
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): OOMKilled is a memory limit; unauthorized on image pull is registry credentials; DiskPressure=True is node disk pressure; a Terraform plan destroying a Cloud SQL instance is dangerous.
- **Inventory:** three synthetic customer environments with tier, SLA and region; the tier decides severity.
- **Verifier:** evidence ids exist, a fault matches, cause, cited signals, environment, severity and action all equal the re-derived values.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
