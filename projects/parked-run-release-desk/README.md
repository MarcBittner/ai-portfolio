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
This desk says which jobs would fail, and what to change first.

**Live demo: [parked-run-release-desk-demo.tanglement.dev](https://parked-run-release-desk-demo.tanglement.dev)**

All jobs, workflows and accounts are invented.

![Fifteen open runs that cross the release window and would fail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/parked-run-release-desk/docs/screenshot.png)

## Try it

1. The page opens on **Production**: *Hold. 15 of 22 open runs would fail after this apply.* Press **Staging**. The same release says *Go*, because its two test runs need nothing that the release takes away. Go back to **Production**.
2. Press **cr-1031-asthma-leaflet**. Once its medical review is approved, it calls the new `render-package` without `market`, which that code now requires.
3. Under **What has to change first**, open the line about `NextStep` and choose to run old and new `plan-step` side by side. Those runs turn safe, but the role does not let new runs call the new alias.
4. Press **Take the advice for all**. The verdict turns to *Go*: 21 runs survive and one ends before the window. Below are the runbook, the Terraform changes and two rollbacks. One is safe.
5. Press **Undo all** and set **Release window (UTC)** to 30 December 2026, 22:00. One failing run is left, and the advice is now to wait 11 hours.

## What it does

| Part | What it does |
|---|---|
| Verdict | Hold, Go or Check by hand, for your release window |
| Open agent runs | Each run up to its time limit, its next steps and the code they call |
| What has to change first | Each cause, its ways out, what they cost, and why some do not work |
| If it goes wrong | Tests two rollbacks against new runs |
| Runbook, Changes to merge, Status note | Steps, Terraform edits and a message for stakeholders |
| Your own files | The same check on files you edit or choose |

## Why it is built this way

- **A run keeps the workflow it started with, but not the code.** A function called by its bare name, or by an alias that moves, runs the new code at once. A call to a numbered version does not.
- **Ways out are tried, not suggested.** Each is applied to a copy of the release and checked again. New runs are tried with one example input per workflow.
- **The advice is the way out that leaves the least to own.** You can pick another. A policy line beats a second function, which beats a code change. A wait of up to 12 hours beats those two.
- **Gaps are named.** A missing contract, a service the desk does not follow, an input that hangs on an unknown answer or a run inside a parallel branch gives *Check by hand*, unless something else already fails.
- **The plan is Terraform's own output, not a live account's.** `terraform show -json` wrote both samples against a local AWS emulator. They are cut to the resource changes, and the emulator's address is replaced.

![After the advice: which rollback is safe, the runbook and the changes to merge](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/parked-run-release-desk/docs/detail.png)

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
| Tests | pytest on small releases worked out by hand, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
pip install -e ".[dev]"
cd web
npm ci
npm run build
cd ..
python -m uvicorn parkedrun.main:app --app-dir src --port 8080 &
pytest -q
cd src/parkedrun/samples/production
python -m parkedrun plan.json contracts.json runs.json --window 2026-12-17T18:00:00Z
```

The last command exits with 1 on Hold, to stop a pipeline.

## Technical details

- **Privacy:** the server keeps no visitor files. **Reset sample data** clears the page.
- **Your files:** a plan from `terraform show -json`, runs from `python -m parkedrun.export_runs`, and contracts from your build: per image tag, a JSON schema of the input and an example output.
- **Limits on the page:** 3 MB, 2,000 runs and 8 seconds, whichever comes first. The sample repeated to 500 runs took about 5 seconds on half a CPU, and 1,000 were refused. The command line has 15 minutes.
- **What it follows:** Task, Choice, Wait, Pass, Parallel and Map states in JSONPath, inline and attached IAM policies, and Lambda, SQS and DynamoDB targets. New `pattern` and `format` rules in a contract are named, not tested.
- **What it cannot know:** steps a run takes between export and apply, or whether real data matches the examples. Loops are followed twice round.
- **Exporter:** tested against a stand-in for the AWS CLI, not a live account.
- **Not included:** sign-in, the apply itself, queued messages, AWS CDK.
