# AWS landing zone planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://terraform-org-landing-zone-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

A platform team often runs production beside test systems in one cloud account, so one
mistake can reach both. This app plans a layout with separate accounts, lists the missing
safeguards, and lets a reviewer apply each fix in a simulation.

**Live demo: [terraform-org-landing-zone-demo.tanglement.ai](https://terraform-org-landing-zone-demo.tanglement.ai)**

The service, resource counts, costs and account names are invented. Nothing touches a real AWS account.

![The account layout and the open guardrail findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-org-landing-zone/docs/main.webp)

## Try it

1. Press **1. Plan the landing zone**. A table shows the accounts in each group below the management account, and 8 findings are open.
2. Press the finding **Prod shares a workload account with non-prod**. It is marked blocked, because it would move 42 live resources without a rehearsal, and **Approve and apply** is greyed out.
3. Press **Use the safe alternative**, then **Approve and apply**. The count goes from 6 accounts to 8, and from 8 open findings to 7.
4. Press **Render Terraform**. The backend, module, account and organization files appear.
5. Press **Show evidence** for four control checks, then **Run eval** for the planner's score.

## What it does

- **Layout.** Lists the groups (organizational units) under the management account, the accounts in each and the blocking policies listed beside each.
- **State.** Shows where Terraform keeps its record of what exists: bucket, key, encryption and lock.
- **Findings.** Checks 8 safeguards. Opening a finding shows the planned change lines, plus pass or fail checks.
- **Audit log.** Records approvals, applies, and refusals of blocked or unapproved changes for your browser session.
- **Files.** Writes backend, module, account and organization guardrail files as Terraform text.
- **Evidence.** Marks four controls pass or fail, with a JSON download.

## How the AI is kept honest

A language model writes one short note about the finding you open. Rules in Python do the planning.

- **The model explains, the rules decide.** Findings, checks and files are computed in code. The model receives the finding's title, reason and check results, and its reply is shown only as the AI note. The limit: what the note says in words is not checked.
- **A made-up large figure drops the note.** A reply is kept only if it quotes a figure of two or more digits, and each such figure appears in the finding. Single digits and numbers written as words are not checked.
- **The direct prod move cannot be approved here.** Its button is greyed out, and the approve call refuses it. The limit: the server trusts the list of applied changes that the page sends, so a hand-made request can plan as if the move had happened.
- **Apply needs an approval first.** The apply call refuses a change with no approval under the same session id; callers who send no id share one. The page makes both calls from one button, so there is no second reviewer.

![The blocked direct move with its failed check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-org-landing-zone/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> M[Planning rules]
  A --> R[Terraform text writer]
  A --> X[Note checker]
  X -->|optional| G[Model gateway]
  A --> L[Session log in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static page |
| Files | Generated Terraform text, plus reference modules in `terraform/modules/` |
| AI | A model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/terraform-org-landing-zone
bash run.sh setup
bash run.sh test
bash run.sh lint
bash run.sh eval
bash run.sh serve   # http://127.0.0.1:8024
```

Without `LLM_GATEWAY_URL` the note is the built-in reason.

## Technical details

- **Privacy.** There are no accounts. The audit log lives in server memory under a random id kept by your browser tab, for the 300 most recent sessions. With the model on, the finding text and your network address go to the gateway.
- **Score.** The eval runs the planner on the seeded setup and 60 generated ones. The generator was written alongside the rules, so it catches regressions and is not a benchmark.
- **Limits.** This is a model of a landing zone, not a live AWS call. The generated files are not run against AWS, and their module sources point to an example address. The organization guardrail file does not change when you apply fixes.
- **Data.** Service name, region and environments start from fixed defaults. The page has no form to change them; the API accepts other values.
- **Not included.** Real account creation, state migration and sign-in.
