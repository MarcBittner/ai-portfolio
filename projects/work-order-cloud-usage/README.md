# Cloud usage and compliance by Work Order

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://work-order-cloud-usage.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

A cloud engineer on a government program reports each month what each Work Order, a funded
piece of work, used in AWS and Azure. This page adds that up, shows unused prepaid capacity,
missing tags and workloads in the wrong security level, and writes the report.

**Live demo: [work-order-cloud-usage.demo.tanglement.ai](https://work-order-cloud-usage.demo.tanglement.ai)**

All resources, prices and Work Orders are invented.

![Usage, reservations and tagging by Work Order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/work-order-cloud-usage/docs/main.webp)

## Try it

1. On the `vm-gpu-training` row, pick WO-002 and press **Apply tags**. **Cost assigned to a Work Order** rises from 85.4% to 98.2% and a Terraform block appears.
2. On the `eks-partner-gateway` row, press the button that plans a move to AWS IL5. **Below required impact level** drops from 1 to 0 and the projected cost goes up.
3. In the plan text box, change `0.0.0.0/0` to the private range 10.8.0.0/16 and press **Check plan**. **Open plan findings** drops from 5 to 4.
4. Press **Download POA&M CSV** to get the open items as a file.
5. Press **Build monthly report** to read the report with your changes. **Reset sample data** puts the sample back.

## What it does

| Part | What it does |
|---|---|
| Compute and storage by Work Order | Hours, storage, cost so far and projected cost |
| Prepay and reservations against actual use | Unused money or hours over the commitment |
| Tagging compliance | Missing tags, with a tag fix for Terraform |
| Workload placement across impact levels | Workloads below or above the level their data needs |
| Terraform plan check (NIST 800-53) | Findings from a pasted plan, and a list of open items |
| Monthly report | A Markdown report of the above |

## Why it is built this way

- **Impact levels are compared by rank.** A workload below its data's level is a violation, and one above it is flagged as costing more. The limit: it is a flag, not a block.
- **Projections come from use so far.** Cost and hours are scaled in a straight line from day 20 of 30. A workload with a spiky month will differ.
- **The plan check reads the resolved plan.** It takes `terraform show -json` output, so variables are already filled in. It is a small rule set, and a clean result is not an assessment.
- **Your changes stay in the page.** They are sent with each request and the server does not keep them. A reload loses them.

![Placement and plan findings after changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/work-order-cloud-usage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page with your changes] --> A[FastAPI]
  S[Sample resources and reservations] --> R[Rules]
  A --> R
  R --> B
  R --> E[Report and CSV]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic |
| Page | One static HTML file with no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/work-order-cloud-usage
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn woreport.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Plan checks:** open IPv4 ingress on security groups (SC-7), allow statements with action `*` (AC-6), peering where one level tag is IL5 and the other differs or is missing (AC-4), old TLS (SC-8) and public storage (SC-7). Other resource types and service wildcards such as all S3 actions pass.
- **Placement:** the price of a move uses fixed multipliers per level, which are invented.
- **Privacy:** no sign-in. A pasted plan is sent to the server to be checked, and the code does not store it.
- **Not included:** connections to real cloud or billing accounts, or a full control catalog.
