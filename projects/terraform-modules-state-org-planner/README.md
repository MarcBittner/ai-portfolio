# AWS landing zone planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://terraform-modules-state-org-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

A team putting a service on AWS must decide which accounts to use and where Terraform keeps its
records. This app lays out a plan, lists the weak spots and drafts the Terraform for review.

**Live demo: [terraform-modules-state-org-planner.demo.tanglement.ai](https://terraform-modules-state-org-planner.demo.tanglement.ai)**

The service, accounts and figures are invented. Nothing touches a real AWS account.

![The planned accounts, state settings and open findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-modules-state-org-planner/docs/main.webp)

## Try it

1. Press **1. Plan the landing zone**. You see the member accounts by organizational unit, the state backend, how the account count grows with more services, and eight findings.
2. Press **2. Try the unsafe shortcut (blocked)**. Moving production in one go fails a check, and **Approve and apply** is greyed out.
3. Press **Use the safe alternative**, then **Approve and apply**. Accounts go from 6 to 8, and the audit log records both actions. The apply is simulated.
4. Press **4. Generate the Terraform** to see the backend, module calls and account entry for production.
5. Press **6. Evidence and eval**: four control areas marked pass or fail, then a PASS from the built-in evaluation.

## What it does

| Part | What it does |
|---|---|
| AWS Organizations layout | Places member accounts under organizational units with their guardrail policies |
| Guardrail findings | Lists gaps in accounts, state storage, logging, regions and permissions |
| Proposed change | Shows the diff, the checks and a short note on one fix |
| Audit log | Records approvals and simulated applies |
| Terraform files for prod | Renders six text files |
| Guardrail evidence | Maps some of the settings to four control areas, with a JSON download |
| Eval | Scores the findings on the sample and 60 generated setups |

## How the AI is kept honest

- **The model writes a note and code decides.** Findings, checks, diffs and files come from fixed rules. A connected model only explains the open proposal, labelled "AI note". Its words are not checked.
- **The note gets a rough figure check.** A reply with no figure of two or more digits is not used, nor is one where such a figure, as the check reads it, is missing from the computed facts. It is a text match, so a real figure used wrongly slips past.
- **The apply call asks for approval first.** It refuses a change name that was not approved in that browser session, and the approve call refuses the blocked move. The browser holds the list of applied changes, though, so a hand-made request can put the blocked move into a plan.
- **The direct production move is marked blocked.** It would move 42 live resources at once. This is a rule written for that one change, not an analysis of real Terraform plans.

![The blocked production move with its checks and the safe alternative](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-modules-state-org-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> M[Plan and findings rules]
  A --> R[Terraform renderer]
  A --> E[Note writer]
  E -. optional .-> L[Model server]
  L --> N[Figure check]
  A --> S[Audit log in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional server with a `/v1/chat/completions` route, set by `LLM_GATEWAY_URL` |
| Output | Terraform text, plus reference modules in `terraform/modules` |
| Data | No database |
| Tests | pytest, ruff, and a generated evaluation |

## Run it

Needs Python 3.11 or newer. Without a model the built-in reasons are shown.

```bash
cd projects/terraform-modules-state-org-planner
bash run.sh setup
bash run.sh test
bash run.sh lint
bash run.sh eval
bash run.sh serve   # http://127.0.0.1:8024
```

## Technical details

- **The rendered files are a draft.** They will not apply as they are: the network module is not in the repository, several variables are never declared, `state.tf` passes `kms_key_id` while the reference module takes `kms_key_arn`, and module sources point at example.com.
- **Region rule gap:** the diff attaches the region policy to both workload units, but the rendered file attaches it to the non-production one.
- **Scope:** the page plans one sample service, `telemetry-ingest`, in `us-east-2`. Other names, environments and regions are available through the API only. Only the `prod` environment is rendered, and before the split it sits in the shared non-production account.
- **Approval:** one button approves and applies. There is no second reviewer and no login.
- **State:** the audit log is kept in memory for up to 300 browser sessions and is lost on restart.
- **Privacy:** with a model set and the model box ticked, the change title, its reason, the check results and the visitor's address are sent to that server.
- **Evidence:** the control labels are a reading aid, not an audit.
- **Evaluation:** its generated setups come from code written beside the rules, so it catches regressions and is not a benchmark.
- **Failures:** some badly shaped model replies make the note request fail, and the proposal then shows without a note.
