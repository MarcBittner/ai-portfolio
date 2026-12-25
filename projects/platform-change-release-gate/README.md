# Platform change release gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-change-release-gate-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)

Platform teams have to decide whether an infrastructure change is safe to ship. This app flags
dangerous items in a Terraform plan, decides the next step of a canary rollout from error rates,
and checks what an AI agent wants to do. It applies nothing.

**Live demo: [platform-change-release-gate-demo.tanglement.ai](https://platform-change-release-gate-demo.tanglement.ai)**

The plan, the rollout numbers and the agents are invented.

![The findings for the sample plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-change-release-gate/docs/main.webp)

## Try it

1. Press **Review the seeded plan**. The verdict is blocked: a database that would be replaced, port 3306 open to the internet and an IAM policy that grants every action.
2. Press the healthy, slow-leak, bad-deploy and budget-spent buttons in turn. The answers are promote, hold, rollback to 0% traffic and hold.
3. Under "Check an AI agent's tool call", press each sample. You see allowed calls and denied ones, with the rule that decided.
4. Press the deploy agent's production rollout sample, then **Approve as a named human**. The call changes from needs approval to allowed.
5. Read the audit log at the bottom.

## What it does

| Part | What it does |
|---|---|
| Review the Terraform plan | Runs the rules over the sample plan or pasted plan JSON; some pasted plans end in an error |
| Decide the rollout | Decides the next step of a canary from two burn rates, latency and remaining error budget |
| Check an AI agent's tool call | Answers allow, deny or needs approval for a sample call |
| Audit log | Lists the latest decisions |

## Why it is built this way

- **Rules decide.** Plan findings, rollout decisions and tool checks are plain code with no model, so the same input gets the same decision. The limit: the rules look only for the patterns listed below.
- **Rollback needs two windows.** The gate rolls back when the five minute and one hour burn rates are both over 14.4 times. A spike that high in the five minute window alone holds the rollout instead. A burn rate is the error rate divided by the 0.1% that the 99.9% target allows.
- **A spent budget stops promotion.** With a tenth or less of the error budget left, the gate holds, unless both burn rates call for a rollback.
- **Unknown means deny.** An agent with no policy, or a tool or environment outside its list, is refused. The limit: the caller states which agent it is, and nothing proves it.

![A rollout decision and a tool call check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-change-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One web page] --> A[FastAPI routes]
  A --> R[Plan rules]
  A --> G[Rollout gate]
  A --> C[Agent policy check]
  R --> L[(Audit log in memory)]
  G --> L
  C --> L
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file |
| Storage | No database |
| Sample infrastructure | A short Terraform file |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8080.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn release_gate.api:app --port 8080
```

## Technical details

- **Plan rules.** The code reads ingress on `aws_security_group_rule`, and destroy or replace of `aws_db_instance`, `aws_rds_cluster`, `aws_ebs_volume` and `aws_efs_file_system`. It flags a database instance with encryption or multi-zone set to false, and a volume with encryption set to false. It flags an allowed action of `*`, or one ending in `:*`, in `aws_iam_role_policy` and `aws_iam_policy`, and it notes a node group version change.
- **Blocking.** Open ingress blocks on ports 22, 3306, 5432, 6379 and 3389 and warns on others. It reads the first port of a range and the IPv4 open range only.
- **Other holds.** Where rollback does not apply, a five minute burn of over 6 times or a 95th percentile latency over 400 ms holds the step.
- **Input checks.** A few patterns for keys and for injected instructions. A reworded instruction or another key format passes.
- **Approval.** The approval is a flag on the request. It records no name.
- **Audit and privacy.** The log keeps the latest 200 decisions in memory, shared by all visitors. It does not store plan contents or tool input.
- **Terraform.** `infra/main.tf` sketches resources like those in the sample plan. The app does not run it.
- **Not included.** No connection to a cloud account or cluster, and no sign-in.
