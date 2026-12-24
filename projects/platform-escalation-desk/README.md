# Platform Escalation Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-escalation-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

First-line support hits a problem it cannot fix: a service keeps restarting, logs are gone,
a database has no backups. This desk shows the on-call engineer the evidence, checks the
fix before it is applied, and writes the incident notes.

**Live demo: [platform-escalation-desk-demo.tanglement.dev](https://platform-escalation-desk-demo.tanglement.dev)**

All services, alerts and incidents are invented.

![A memory fix with its one-line Terraform change and five passing checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-escalation-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then pick **Enrollment API tasks keep restarting**. The evidence says memory peaked at 735 MiB in a 512 MiB task.
2. Type `768` in **Task memory (MiB)** and press **Check change**. Two checks fail, because 768 is not a valid task size and is too small to clear the alert. **Apply change** stays off.
3. Type `1024` and press **Check change**. You see a one-line Terraform change, five passing checks, and an extra $3.24 per month.
4. Press **Apply change**. The alert now reads "Resolved", and the services table shows 1024.
5. Press **Write incident notes**. You get a root cause analysis and a runbook entry, with a line saying whether a model worded the summary.

## What it does

| Part | What it does |
|---|---|
| Escalations from Tier 1 | Three alerts with priority and who raised them |
| Evidence and runbook | What was seen, and the steps to follow |
| Fix in Terraform | A new value, the change it makes to the file, the checks and the cost |
| Incident notes | Root cause analysis for the team and a runbook entry for first-line support |
| Services, as defined in Terraform | Size, tasks, log days, backup days, cost and open alerts for each service |

## How the AI is kept honest

- **The model writes one paragraph.** It may word the incident summary. The impact, evidence, root cause, fix and runbook are copied from the record.
- **That paragraph is checked.** Code rejects it if it does not name the service, uses a number that is not in the record, or runs past 80 words. A plain template takes its place, and the page gives the reason.
- **The model has no say in the change.** Plain rules check the task size, log retention, backups, the task count, and whether the alert clears. The server refuses a change that fails, even if the button is bypassed.
- **The table, the checks and the change read one Terraform text.** The evidence does not: it is fixed sample text, so after a fix it still shows the old value.

![The same fix refused at 768 MiB, with the two failing checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-escalation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  F[infra/services.tf] -->|read at start| M[Copy in memory]
  A --> K{Pipeline checks}
  K -->|pass| M
  K -->|fail| B
  M -->|services and change| A
  A -->|facts of a fixed alert| L[Language model] --> C{Text check} --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Infrastructure code | Terraform for ECS Fargate services, CloudWatch logs and alarms, and RDS databases |
| Page | One HTML file with its script inline, no build step |
| AI | A model behind a chat completions endpoint, set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run from this folder. Without `LLM_GATEWAY_URL` the summary comes from the template.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn escalations.app:app --port 8080   # http://localhost:8080
```

## Technical details

- **Nothing real is changed:** applying a fix edits the copy in memory. The app has no cloud credentials and never runs Terraform.
- **Shared state:** all visitors see the same desk. **Reset sample data** or a restart brings the three alerts back.
- **Checks:** log retention must be one of CloudWatch's values from 90 to 1827 days. CloudWatch also takes some longer ones, which the app refuses. Backups must be kept 7 to 35 days. Memory must cover the peak plus 25%.
- **Cost:** compute only, from approximate on-demand rates written in `src/escalations/checks.py`.
- **Privacy:** the page asks for no personal data. The visitor's network address is sent to the model endpoint as `x-visitor-id`.
- **Tests:** a change touches only the named service, bad values are refused, all three alerts can be fixed and written up, and a summary with an invented number is replaced.
- **Not included:** sign-in, Terraform state, a real plan against a cloud account, and live telemetry. The evidence is sample text.
