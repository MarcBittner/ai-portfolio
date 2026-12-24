# Parked Run Release Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://parked-run-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

AI agents often stop and wait days for a person to approve their work. If the platform is
updated meanwhile, the waiting job can fail when the approval comes, days after the release.
This desk says which open jobs would fail, and what to change first.

**Live demo: [parked-run-release-desk-demo.tanglement.dev](https://parked-run-release-desk-demo.tanglement.dev)**

All jobs, workflows and accounts are invented.

![Fifteen open runs that cross the release window and would fail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/parked-run-release-desk/docs/screenshot.png)

## Try it

1. The page opens on **Production**: *Hold. 15 of 22 open runs would fail after this apply.* Press **Staging**. The same release says *Go*, because no old run waits there. Go back to **Production**.
2. Press **cr-1031-asthma-leaflet**. It waits for medical review. Once approved, it calls the new `render-package` without `market`, which that code now requires.
3. Open **3 open runs will not find what they read at NextStep** and press **Run old and new plan-step side by side, with a second alias**. Those runs turn safe, and a new problem appears: the role does not let new runs call the new alias.
4. Press **Take the advice for all**. The verdict turns to *Go*. Below are the runbook, the Terraform changes, and why a full revert would break runs while putting back only the workflow definitions would not.
5. Press **Undo all** and set **Release window (UTC)** to 30 December 2026, 22:00. One run is left, and the advice changes from a second function to waiting 11 hours.

## What it does

| Part | What it does |
|---|---|
| Verdict | Hold, Go or Check by hand, for the release window you set |
| Open agent runs | Each run from its start to its time limit, with its next steps and the code each one calls |
| What has to change first | Each cause, the ways out, what each costs, and which do not work and why |
| If it goes wrong | Tests two rollbacks against runs that start after the release |
| Runbook, Changes to merge, Status note | Ordered steps, Terraform edits, and a message for stakeholders |
| Your own files | The same check on a plan, runs and contracts that you edit or choose |

## Why it is built this way

- **A run keeps the workflow it started with, but not the code.** A function called by its bare name or by an alias that moves runs the new code at once. The desk follows every step still to come and looks up which code will answer.
- **Ways out are tried, not suggested.** Each is applied to a copy of the release, and every run is followed again. Leaving `render-package` out, for example, breaks new runs.
- **The advice is the way out that leaves the least to own.** A policy line beats a second function, which beats a code change. A wait of 12 hours or less beats all but a policy line or a kept resource.
- **What cannot be read is never called safe.** A missing contract, a run inside a parallel branch or a policy outside the plan gives *Check by hand*.
- **The plan is real.** `terraform show -json` wrote both samples, with the AWS provider, against a local AWS emulator. See `samples/`.

![One run followed to the step that fails, with its input beside the new contract](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/parked-run-release-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI: main.py]
  C[Command line] --> D
  A --> D[desk.py: verdict, ways out, rollback]
  P[Terraform plan] --> R[plan.py: AWS before and after] --> D
  X[export_runs.py] --> U[runs.py: open runs] --> D
  K[Contracts per image tag] --> D
  D --> W[walk.py: follows a run through its workflow]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic, jsonschema |
| Page | TypeScript, React 18, Vite |
| Samples | Terraform, the AWS provider and moto |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
pip install -e ".[dev]"
(cd web && npm ci && npm run build)
python -m uvicorn parkedrun.main:app --app-dir src --port 8080 &
pytest -q
cd src/parkedrun/samples/production
python -m parkedrun plan.json contracts.json runs.json --window 2026-12-17T18:00:00Z
```

The last command suits a pipeline: it exits with 1 on Hold.

## Technical details

- **Privacy:** the server keeps no state and no visitor files. **Reset sample data** clears the page.
- **Your files:** a plan from `terraform show -json`, the runs from `python -m parkedrun.export_runs`, and contracts: a JSON schema of the input and an example output per image tag. Your build must supply those.
- **Limits on the page:** 3 MB, 2,000 runs, 8 seconds. The command line has 15 minutes.
- **What it follows:** Task, Choice, Wait, Pass, Parallel and Map states in JSONPath, inline and attached IAM policies, and Lambda, SQS and DynamoDB targets. JSONata workflows are reported as unread.
- **What it cannot know:** steps a run takes between the export and the apply, or whether real data matches the example outputs. Loops are followed twice round.
- **Exporter:** tested against a stand-in for the AWS CLI, not a live account.
- **Tests:** small releases worked out by hand, the sample, wrong files and hostile schemas.
- **Not included:** sign-in, applying changes, queued messages, AWS CDK input.
