# Windows servers rebuilt from a golden image

[![No live demo](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/windows-fleet-rehydrate-desk)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

A team that moves Windows servers to AWS must be able to rebuild any one of them from a
known image, and find out why something got slower. This app drafts that setup from a
description, checks templates, rehearses a rebuild and sorts a trouble ticket.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/windows-fleet-rehydrate-desk)**

The workloads and tickets are invented. Nothing here touches an AWS account.

![A described workload turned into settings and a CloudFormation template](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/windows-fleet-rehydrate-desk/docs/main.webp)

## Try it

1. Start the app and press **Read and build**. You get the settings with a From column, and the generated files.
2. Press **Load the hand-built sample**, then **Check**. Eight problems are listed, each with its fix.
3. Press **Run canary**, then **Approve and rehydrate**. Then pick "image captured without sysprep (fails)" and press **Run canary** again: the rebuild is blocked.
4. Press **Diagnose** on the overnight research batch ticket. Rules confirm that the data volume is at its limit.
5. Press **Run eval**. Fixed cases show expected and actual answers, with a pass or fail gate.

## What it does

| Part | What it does |
|---|---|
| Describe the workload | Reads plain words into bounded settings and builds the files |
| Generated infrastructure | CloudFormation, a Jenkins rehydrate job and a guardrail policy |
| Guardrail check | Runs the rules on a template you paste |
| Rehearse a rehydration | Scripted canary checks, approval, then a replacement timeline |
| Troubleshoot after the move | Rules name a cause, a model may suggest one, or it abstains |

## How the AI is kept honest

- **Code validates the settings.** A size or role from the model that is outside the list is not used. The limit: a number from the model can pass just because its digits appear inside another number in the text.
- **Rules decide the guardrail result.** The check covers the resource shapes it knows. It misses a standalone ingress resource and an IPv6 open rule, so a clean result is not a security review.
- **A failed canary stops the rebuild.** The canary results are scripted per image. No real server is tested.
- **A model cause is marked as a hypothesis.** It needs a listed cause and a real line number. The code does not check that the line supports the cause.

![The hand-built sample with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/windows-fleet-rehydrate-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[Plain description] --> K[Keyword reader]
  W -.optional.-> M[Model]
  K --> V[Validated settings]
  M --> V
  V --> T[CloudFormation, Jenkins job, policy]
  T --> G[Guardrail rules]
  L[Log lines] --> R[Cause rules]
  H[Ticket text] -.-> M
  R -.unclear.-> M
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic |
| Infrastructure as code | CloudFormation, linted by cfn-lint in the tests |
| Model | An optional chat completions endpoint set by `LLM_GATEWAY_URL` |
| Page | One static HTML file |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/windows-fleet-rehydrate-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m rehydrate.evaluate
uvicorn rehydrate.api:app --port 8080
```

Then open http://localhost:8080. With no model, the keyword reader and the rules work alone.

## Technical details

- **Template:** a launch template, an Auto Scaling group with a rolling update, an internal load balancer, a patch window that scans, a CloudWatch agent, alarms and a dashboard. Administration is through Session Manager.
- **Jenkins job:** it calls a `canary.py` that you would have to supply.
- **Deployment:** the template has not been deployed.
- **Data:** no database. Each request is worked on its own.
- **Not included:** a connection to AWS, real health checks or real logs.
