# paved-road-service-scaffolder

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A self-service tool for a small platform team at a payments company. A product engineer describes a new service in plain English. The tool works out what is being asked for, checks it against the platform's standards, generates the Terraform, alerts and deploy pipeline, estimates the monthly cost, and waits for a person to approve before anything is provisioned.

**Live:** https://paved-road-service-scaffolder.demo.tanglement.ai. All data is synthetic and nothing is ever provisioned.

## Try it in three minutes

1. Press **Payout status webhook (messy request)**. The request is one paragraph of normal prose. On the left the tool shows what it understood, and the sentence each field came from.
2. On the right are six findings, five of them blocking: no dead-letter queue on the subscription, an editor role, an API key in an environment variable, a public endpoint for money, no audit retention. Each has a short model note, labelled with the model that wrote it.
3. Press **Apply every platform default**. The findings clear. Open **2. Generated pack** for the Terraform (least-privilege roles derived from what the service uses, dead-letter topic, audit log sink, load balancer with Cloud Armor), the SLO burn-rate alerts, the staging-then-prod pipeline and a cost table.
4. Open **3. Approval and audit**. Press Provision before Approve: it is refused. Approve, then Provision (simulated). The audit log is a hash chain.
5. Go back and try **Card disbursement worker (almost right)**: only three small gaps. **Ledger export job** has none. **Fraud scorer on GKE** is off the paved road. Or write your own request.
6. The **Eval** tab scores the checks against labelled requests, with a regression gate.

## Why it is built this way

- Code decides, the model narrates. Reading the request, the rules, the fixes, the generated files and the cost are plain, tested functions. The model only explains a finding in two sentences, and its reply is shown only if every number in it appears in the facts. Otherwise a template is shown and the label says so.
- Roles are derived from what the service uses (database, topics, secrets), never copied from the request.
- Every fix is a platform default, and the fixed spec is re-checked: a fix must clear its own finding without creating a new one.
- Nothing is provisioned without a named approver, and the spec is frozen once approved.
- The demo works with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/paved-road-service-scaffolder
pip install -e ".[dev]"
uvicorn paveroad.api:app --port 8030      # open http://127.0.0.1:8030
pytest -q
python -m paveroad.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model notes.

## Technical details

- **Intake** (`intake.py`): regular expressions over the sentences of the request pull out name, runtime, ingress, subscriptions, publications, dead-letter settings, datastore, secrets and how they are read, data class, SLO, synthetic check, audit logs and retention, requested roles, team, cost center and environments. The sentence each field came from is returned beside it. Requests are capped at 4,000 characters.
- **Rules** (`rules.py`): nine checks, each with a fix. PR-001 dead-letter, PR-002 basic roles, PR-003 secrets in env, PR-004 public ingress on financial data, PR-005 SLO and synthetic check, PR-006 audit logs and 7-year retention, PR-007 cost labels, PR-008 runtime, PR-009 staging before prod. Blocking findings stop approval. The 7-year window and the 99.9% floor are this demo's stand-in standards, not legal advice.
- **Generation** (`generate.py`): `main.tf` (service account, derived IAM members, Cloud Run, Pub/Sub topics, subscriptions and dead-letter topics, Cloud SQL with point-in-time recovery, audit log bucket and sink, Cloud Armor policy), `monitoring.tf` (SLO, 1 h and 6 h burn-rate alerts, uptime check, dead-letter backlog alert) and a GitHub Actions workflow with workload identity, plan on pull request and staging gating prod. Terraform is not executed: the pack is checked structurally in the eval (balanced braces, no basic roles, no literal secrets, a dead-letter topic per subscription, an audit sink, no public ingress, prod gated on staging).
- **Cost** (`generate.cost`): fixed illustrative list prices per item, summed with `math.fsum`. It is an estimate, not a quote.
- **Model path** (`llm.py`): one call per finding to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, visitor id forwarded; tier and label shown in the UI; offline tier, gateway error or an ungrounded number all fall back to the template. At most 30 notes per session.
- **State**: in memory, 200 sessions with least-recently-used eviction. The audit log is a SHA-256 chain per session. The UI renders all text with `textContent`.
- **Eval** (`evaluate.py`, report in `eval-report.md`): seven labelled requests; per-rule precision, recall and F1; whether applying every default clears the findings; structural checks on the generated pack. Floors: F1 0.95, the rest 1.0. A test breaks a rule on purpose to prove the gate fails.
- **Limits**: the extractor understands the phrasing patterns above, not arbitrary prose. GKE and non-GCP targets are flagged, not generated. The gate is simulated.
- **Stack**: Python 3.11, FastAPI, one static page. One container, `$PORT`, `GET /health`, 192 MB.
