# terraform-modules-state-org-planner

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Run dev, staging and production from one Terraform standard on AWS Organizations: reusable modules, remote state backends and a workspace strategy, across accounts that scale. Plan a multi-account AWS landing zone and the Terraform that runs on it. Given a service, its environments and a region, the planner lays out AWS Organizations accounts and OUs, chooses the remote state backend and workspace strategy, renders the Terraform modules and backend files for dev, staging and production, and finds the guardrail gaps before anything is applied. Code decides what is allowed; a language model only explains the proposal to a reviewer.

![The landing zone plan, guardrail findings, Terraform files and evidence](docs/screenshot.png)

## Try it in three minutes

1. Press **Plan the landing zone**. The page shows the Accounts layout (management, security, infrastructure, and workload accounts under Workloads/Prod and Workloads/NonProd), the state bucket and key, the workspace policy, and how the organization grows when more services onboard.
2. Open **Prod shares a workload account with non-prod**. The direct move is blocked: it would move 42 live resources without a rehearsal. Press **Use the safe alternative**: create the prod account through the account factory, start a fresh state key, and keep the old workspace read-only for a scheduled migration.
3. Press **Approve and apply**, then **Generate the Terraform**. The files show the S3 backend (`encrypt = true`, locking, KMS key), the pinned module calls, and the account-factory entry.
4. Apply the remaining findings one by one: state bucket into the workload account, customer-managed KMS key, lock file, bucket hardening, organization CloudTrail, region SCP, and the scoped IAM role. Every apply is written to the audit log.
5. Press **Draft the PR note** (or open any finding with the model checkbox on) to get a short explanation. Every number in the model text must appear in the computed facts.
6. **Guardrail evidence** maps the current configuration to four control areas; **Eval** scores the planner on generated configurations.

## Why it is built this way

- Environment isolation is an account boundary, not a Terraform workspace. Workspaces are keys in one state bucket, so they stay for short-lived previews only.
- State lives with the resources. Each workload account owns its state bucket, encrypted with a customer-managed key and locked, with Block Public Access and versioning on.
- Guardrails attach at the OU once. An account created later by the account factory inherits the SCPs and the organization trail, so the multi-account layout scales without per-account drift.
- A change that touches live production state is blocked unless it is staged: the direct move fails the blast-radius checks and the safe alternative passes.
- The model never decides. Its paragraph is shown only if every figure in it appears in the computed facts; otherwise the built-in rationale is shown and labelled.

## Run it

```bash
cd projects/terraform-modules-state-org-planner
./run.sh setup
./run.sh test && ./run.sh lint
./run.sh eval
./run.sh serve                       # http://127.0.0.1:8024
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written explanations.

## Technical details

- **Stack.** Python 3.11, FastAPI, one static page, a small container. Reference Terraform modules live in `terraform/modules/`.
- **Model** (`src/terraform_modules_state_org_planner/model.py`). Accounts and OUs from the request (shared account or one account per environment, plus extra services), state strategy (bucket, key, encryption, lock, workspace policy), eight guardrails, findings with diffs, and blast-radius checks (guardrails never removed, live state moves, accounts touched, approved region, state cost).
- **Terraform rendering** (`render.py`). Generates `versions.tf` (S3 backend with key, region, KMS, lock file or DynamoDB table), `main.tf` (pinned `service-baseline` and optional `network-baseline` modules and scoped IAM actions), `state.tf`, `prod.tfvars`, the account-factory entry and the organization guardrails.
- **Fixes and convergence** (`model.findings`, `model.convergence`). Each finding carries one change; the prod account split also offers a safe staged alternative. Applying every safe fix clears all findings.
- **Blast-radius guard** (`api.py`). A change needs approval before apply, a blocked change cannot be approved, and every approve, refuse and apply is written to the session audit log.
- **Explain** (`explain.py`, `llm.py`). Client for the shared free gateway (`POST /v1/chat/completions`), visitor id forwarded; `fallback` and `offline` tiers are labelled. Number validator: every figure of two or more digits in the reply must occur in the computed facts or check details.
- **Eval** (`evaluate.py`). The seeded landing zone plus 60 generated configurations with gaps injected at 45%, scored on finding precision and recall, convergence after safe fixes, and the blocked-shortcut decision. Gate: precision and recall at least 0.95, convergence at least 0.95, shortcut accuracy 1.0. The generators were written alongside the rule table, so this is a regression guard, not a benchmark.
- **Limits.** The plan is a model of the landing zone, not a live AWS call. Account IDs, email addresses and resource counts are synthetic; the IAM baseline is one role, not a full policy tree; Terraform files are rendered and structurally tested, not run against AWS.
