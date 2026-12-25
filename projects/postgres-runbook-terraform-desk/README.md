# Database runbook and infrastructure review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://postgres-runbook-terraform-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A payments company keeps its databases healthy with checklists run by hand. This app shows
which databases need attention, runs a checklist as code, and reviews the infrastructure
change before it ships.

**Live demo: [postgres-runbook-terraform-desk-demo.tanglement.dev](https://postgres-runbook-terraform-desk-demo.tanglement.dev)**

The databases are invented and nothing touches a real cloud.

![Five databases with their warnings and a resize runbook](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/postgres-runbook-terraform-desk/docs/main.webp)

## Try it

1. Press **Reset the fleet** and read the table. payments-api is at 91% CPU, and events-store is at 93% of its storage.
2. Choose payments-api and **Scale up the instance class**, then press **Dry run**. The log says what each step would do, and the database does not change.
3. Tick **inject a failure at the last step** and press **Apply**. The last step fails, the earlier steps are walked back and the outcome reads "rolled back".
4. Untick it and press **Apply** again. The outcome reads "applied" and payments-api turns green.
5. Press **Same resize, but apply_immediately is on**, which needs approval. Then press **Tidy-up: lower allocated storage on the events database**, which is blocked because it would destroy the database.

## What it does

The app is one page with these parts.

- **Fleet:** five databases with size, load, storage, replicas and transaction id age. Warnings link to a runbook where one exists.
- **Runbooks:** resize, add a read replica, grow storage, or freeze old rows. Each shows the manual steps beside the automated log.
- **Audit:** up to 20 recent runs, shown after you run or reset something.
- **Terraform gate:** five sample plans, plus the latest plan a resize returned. The answer is apply, needs approval or blocked, with its findings.

## Why it is built this way

- **A runbook step has a check, an action, a verification and an undo.** Several checks, verifications and undos do nothing here, because the cloud is simulated. A real vacuum or storage growth cannot be undone.
- **A dry run does not apply anything.** It runs the checks on a copy, says what each step would do up to the first refusal, and is logged in the audit. It cannot foresee a failure that only shows after a real change.
- **A failed run keeps none of its own changes.** The simulator throws away its working copy. Runs that overlap can still overwrite each other. A real cloud would need each undo to work.
- **The gate reads the plan, not the intent.** Fixed rules look at three RDS resource types for deletion, replacement, public access, deletion protection, backups turned off, Multi-AZ, instance class and major version. Other types, and many risky changes, pass without a finding.

![A blocked Terraform plan that would replace the events database](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/postgres-runbook-terraform-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI]
  A --> F[(Simulated fleet in memory)]
  A --> R[Runbooks] --> F
  R -->|resize plan| P
  A --> G[Plan gate] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Runbooks and gate | Python standard library |
| Page | One HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/postgres-runbook-terraform-desk
pip install -e ".[dev]"
pytest -q
uvicorn pgdesk.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Gate input:** the JSON that `terraform show -json` prints. A plan without a list of resource changes is refused, and so is a very large one. The page only sends its own plans. To check another, post it to `/api/gate` inside a `plan` field.
- **Plan from a runbook:** only the resize runbook produces one, and only after a dry run or an applied run.
- **Warnings:** CPU from 70%, connections from 80% of the class limit, storage from 90%, transaction id age from 1.2 billion and replica lag from 10 seconds. A single zone database is flagged unless it serves analytics.
- **Shared state:** one fleet for all visitors, so another person can change what you see. It is lost on restart.
- **Privacy:** there is no sign-in and nothing is written to disk.
- **Tests:** pytest covers warnings, dry run, apply, rollback, refusals, gate verdicts and the API.
- **Not included:** a real database, a cloud account, and applying any plan.
