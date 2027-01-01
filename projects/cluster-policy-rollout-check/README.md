# Cluster policy rollout check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cluster-policy-rollout-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

A platform team changes one cost rule for the Databricks clusters of many teams. Terraform reports no error, and then other teams' jobs do not start. This tool reads the plan and the job lists, names the jobs that would be refused, and works out a safe way to ship.

**Live demo: [cluster-policy-rollout-check-demo.tanglement.dev](https://cluster-policy-rollout-check-demo.tanglement.dev)**

The workspaces, jobs and prices are invented. Terraform made the plans from the code in `infra`.

![Three boxes: what Terraform says, the jobs that could not start, and the workspaces that ship](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cluster-policy-rollout-check/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The red box says that 11 of 26 jobs could not start. The workspace `data-prod/river-gauges-prod` is open and lists its three jobs.
2. At the job `daily-quality-report`, set **New value** to `r7gd.xlarge`. The new policy accepts it and the live policy refuses it. So the job cannot change before the apply, and cannot start after it.
3. Press **Ship with a temporary override**. You get three wider rules for this workspace. The other two rule changes ship now.
4. Open `data-prod/air-quality-prod` and press **Add the moved blocks**. A renamed policy had become a delete and a create, which stops four jobs. Now it stops none.
5. Open **Release plan**. It lists the code edits, the Terragrunt commands for test and production, the jobs to move later, and what is held.

## Screens

| Screen | What it does |
|---|---|
| Workspaces | The refused jobs of a workspace, the reasons, and four routes: ship, fix first, override, hold |
| Release plan | Files, commands and open work in order, ready to copy |
| Check my own plan | Takes your plan JSON and job list for one workspace |

## Why it is built this way

- **A fix is tested against the old policy too.** A job can only change before the apply if both policies accept it. Otherwise the tool closes that route and says which live rule is in the way. The limit: it reads the old policy from the plan, so a later edit by hand is not seen.
- **The override is as narrow as the blocked jobs.** It widens only the rules that stop a live job in that workspace, and is checked against the workspace's jobs again. The limit: a rule with no simple union becomes "any value" until you delete the override.
- **What cannot be judged is not a pass.** A shared cluster outside the files, a policy family, an unknown rule type or a missing run-as identity reads "Cannot tell" and holds the workspace until a person ticks it. The limit: the tick is trusted.
- **The sample repairs were planned again by Terraform.** The override, the moved blocks and the restored group went back into the code. The new plans in `tests/replanned` show no delete and no refused job. The limit: they were made from a state file, not from a workspace.

![A new node type that the live policy refuses, and the override that solves it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cluster-policy-rollout-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[Terragrunt plan JSON] --> P[plan.py]
  J[Job lists and groups] --> R[rollout.py: routes]
  P --> R
  R --> U[rules.py: policy language]
  R --> W[transition.py: wider rules]
  R --> S[schedule.py: next start]
  R --> L[release.py: release plan]
  L --> A[FastAPI and page]
  R --> C[Command line for CI]
```

## Stack

| Layer | Choice |
|---|---|
| Check | Python 3.11, standard library only |
| Web | FastAPI, Uvicorn, one page in plain JavaScript |
| Infrastructure code | Terraform module, Terragrunt units, `databricks` provider |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11.

```bash
cd projects/cluster-policy-rollout-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m policy_rollout --plans src/policy_rollout/sample/plans --inventory src/policy_rollout/sample/inventory.json
python -m uvicorn policy_rollout.main:app --port 8080
```

Then open http://localhost:8080. The command before it is the pipeline check. It exits with 1 while a workspace is held, as it is here. `infra/ci/gitlab-ci.yml` shows it in a merge request.

## Technical details

- **Main assumption:** a job cluster is created new for each run, and a spec that breaks its policy is refused then. Try one job in a test workspace first. The same is assumed for a deleted policy and for lost access.
- **Rules covered:** fixed, forbidden, allowlist, blocklist, regex, range and unlimited, with optional fields, defaults and wildcards. `dbus_per_hour` is not worked out.
- **Savings:** node hours of 30 days times the price difference, for the same run time. Own plans get no prices.
- **Privacy:** the server stores and logs no file. The browser tab keeps your files until you reset or close it. Job lists can name people, so handle them under your own data rules.
- **Limits:** the page takes 2 MB and 300 jobs. Patterns are matched in linear time, so a hostile one cannot hang the server.
- **Left out:** a live workspace connection, because a public page should hold no token. Instance pools, libraries and cluster counts are not checked.
- **Option not taken:** asking Databricks for compliance after the apply. It is exact, but the jobs are already refused by then.
- **At ten times the size:** run the command line for each account and keep the job lists in object storage.
