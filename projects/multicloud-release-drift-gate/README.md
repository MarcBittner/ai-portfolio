# Multicloud release drift gate

One product release often runs in several places: your own cloud, another cloud, a customer's private network, a server room. Someone fixes a problem by hand in one of them, and from then on the code no longer describes what is running. This app reads what Terraform says is different and answers two questions: can this release be promoted, and which hand-edit is causing the errors in the logs.

Live: https://multicloud-release-drift-gate.demo.tanglement.ai

## Try it (about 3 minutes)

1. The page opens on **GCP SaaS**: HOLD. A memory limit was lowered by hand, the error budget is paging, and the model points at the log lines that prove it.
2. Click **Customer VPC**: a database was left open to the internet and backups were shortened.
3. Click **AWS SaaS**: only a tag differs, so it passes.
4. Click **On-prem**: this plan is real `terraform show -json` output, captured from a throwaway Kubernetes cluster after editing it with `kubectl`.
5. Approve or reject the proposed step and watch the change record grow. Nothing is executed.
6. Scroll down and paste your own plan JSON.

## Why it is built this way

- **Code decides, the model explains.** Whether to promote comes from rules you can read and test. The model only picks which change explains the logs, and its answer is thrown away if it cites a change or log line that does not exist.
- **It says who answered.** The page labels the model used, and says so when no model answered and a keyword rule picked instead.
- **A person approves.** The server recomputes the proposed step on approval, and each decision goes into a hash-chained record.
- **One module for every target.** The same Terraform module deploys to EKS, GKE, AKS and on-prem; only the login differs.

Environments, logs and metrics are synthetic. The error budget and restore dates are sample values, not live monitoring.

## Technical details

| Part | Where |
|---|---|
| Plan parsing and drift classes | `src/release_gate/drift.py` |
| Burn-rate alerts (99.9% target, 14.4x over 1h and 5m pages, 6x over 6h and 30m tickets) | `src/release_gate/slo.py` |
| Promote or hold (also holds if no restore was tested in 90 days) | `src/release_gate/gate.py` |
| Model prompt, citation check, keyword baseline | `src/release_gate/triage.py` |
| Labelled incidents | `src/release_gate/evalrun.py` |
| Terraform module and per-cloud roots | `deploy/terraform/` |
| Pipeline templates for GitHub Actions and GitLab CI, sharing `gate.sh` | `deploy/ci/` |
| Runbook | `runbooks/hold.md` |

Limits: all four Terraform roots pass `terraform validate`, but the pipeline templates and the AWS, GCP and Azure roots have not been run against real accounts. The AWS, GCP and Azure sample plans are hand-written in Terraform's format; only the on-prem one is captured. The change record is in memory and resets on restart.

```bash
pip install -e '.[dev]'
ruff check src tests && pytest -q
uvicorn release_gate.app:app --port 8080
LLM_GATEWAY_URL=<openai-compatible gateway> python -m release_gate.evalrun --live
```

API: `GET /health`, `GET /api/scenarios`, `POST /api/analyze` (`{"scenario": id}` or `{"plan": ..., "logs": [...]}`), `POST /api/decide`, `GET /api/audit`, `GET /api/eval`.
