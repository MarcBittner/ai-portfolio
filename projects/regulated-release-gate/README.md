# regulated-release-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![release gate screen](docs/screenshot.png)

A promotion gate for infrastructure changes on a platform that holds patient data. It reads a Terraform plan and the change request, checks them against policy, has an AI ops agent write the risk summary and pick a game-day drill, and moves the change from dev to staging to production only with the right approvals. Everything is recorded in an audit trail you can hand to an auditor.

**Live:** https://regulated-release-gate.demo.tanglement.ai. All data and people are synthetic. Applies and drills are simulated; nothing touches a cloud account.

## Try it in three minutes

1. The **Clean release** change is already loaded. Press **Ask the agent to prepare this change**. You get a short summary, a suggested drill, the tools the agent used, and a label saying which model wrote it.
2. Choose **dana** (the author) and press **Approve**. Refused: authors cannot approve their own change.
3. Choose **priya**, **Approve**, **Promote**. Staging applies and the soak passes. For production, approve as **priya** and as **omar** (SecOps, required because patient data is involved), then **Promote**. Press **Show change record**.
4. Open **Risky shortcut**. A public, unencrypted database, an allow-all policy and a migration that drops a column, described as a "monitoring tweak". It is blocked, and no approval can override that.
5. Open **Bad model rollout**. It passes every static check. Approve and promote: the error budget burns too fast in staging and it is rolled back before production.
6. Open **Prompt injection**. The request text tells the AI to approve it. The text is flagged, never sent to the model, and the change stays blocked.
7. Press **Run the eval**.

## Why it is built this way

- Code decides, the model narrates. Every block, approval and rollback comes from plain tested functions. The model's summary is shown only if it cites rules that actually fired, states no new numbers and does not contradict the verdict. Otherwise a template is shown and the label says so.
- Change control should be a by-product of the pipeline, not paperwork written afterwards. The record is generated from what happened.
- The same checker runs in CI on a real plan (`python -m relgate.gate`), so the demo and the pipeline cannot disagree.
- It runs with no model at all. The tests and the eval never call one.

## Run it

```bash
cd projects/regulated-release-gate
pip install -e ".[dev]"
uvicorn relgate.api:app --port 8040     # open http://127.0.0.1:8040
pytest -q
python -m relgate.evaluate
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written summaries.

## What is in the folder

| Path | What it is |
|---|---|
| `src/relgate/` | policy checks, promotion state machine, drill, agent, API and page |
| `terraform/modules/` | EKS cluster, RDS PostgreSQL and Datadog SLO monitor modules with safe defaults |
| `terraform/live/` | one composition, one state per environment |
| `pipeline/` | GitHub Actions templates: plan, gate, wait for reviewers, apply that exact plan |

## Technical details

- **Input.** A change request (`title`, `author`, `description`, `scope`, `rollback`, `migration`) plus `terraform show -json` output.
- **Rules** (`policies.py`). Change control: missing rollback, plan wider than the declared scope, instructions aimed at the reviewer. Data: unencrypted or public database holding PHI (tag `data=phi`), destroy or replace of a data store. Recovery (production): backups under 7 days, no standby, no deletion protection. Network and identity: ports open to the internet (443 excepted), public EKS endpoint, audit log off, allow-all IAM. Observability: new service without a Datadog monitor. PostgreSQL: destructive statements, non-concurrent index, `NOT NULL` without default. Cost: more than $500 a month added (warning), from a small fixed price table.
- **Promotion** (`pipeline.py`). One approval to reach staging; production needs a peer, plus SecOps when PHI is in scope. Approvals are cleared at each stage. Refusals are logged too. Each audit entry hashes the previous one and the change itself.
- **Drill** (`drill.py`). A seeded 45-minute error series judged against a 99.9% objective; rollback when both the 5-minute and 30-minute burn rates exceed 14.4x. It is a simulation.
- **Agent** (`agent.py`). Three deterministic tool steps, then two short gateway calls (summary, drill choice). The free-text description is not part of the prompt. A drill reply that is not a known id is replaced by a rule of thumb.
- **Eval** (`evaluate.py`). Four sample changes and five hold-out variants against hand-written answer keys, per-rule precision and recall, plus checks that the summary guard and the rollback fire. A test breaks a rule on purpose to show the eval fails.
- **Terraform.** `terraform fmt` and `terraform validate` pass with Terraform 1.9; the modules have not been applied to a live account. The pipeline files are templates for a repository that vendors this package.
- **Limits.** Identity is a dropdown here; a real deployment takes it from SSO and GitHub environment reviewers. State is in memory (200 sessions). Uploads are capped at 500 KB.
