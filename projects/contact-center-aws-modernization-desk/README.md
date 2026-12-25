# Contact center move to AWS modules

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://contact-center-aws-modernization-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A company that runs call center AI tools often inherits a setup built by hand in a cloud
console, with one zone, no database backup and an open login port. This app lists the problems,
plans the move to shared Terraform modules, prices it and checks later changes.

**Live demo: [contact-center-aws-modernization-desk-demo.tanglement.dev](https://contact-center-aws-modernization-desk-demo.tanglement.dev)**

The clients and servers are invented. Prices are rounded list prices.

![The current problems and the migration plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contact-center-aws-modernization-desk/docs/main.webp)

## Try it

1. Open the page. The first section shows 9 problems and $2,049 a month.
2. Press **Plan the migration**. **Monthly after** reads $1,418, **EKS nodes** reads 6 and **Standards check** reads Pass. Six migration waves follow, each with a cutover, a check before going on and a rollback.
3. Set **Client environment** to the health insurer and **Peak call volume next season** to **3x today**. The plan moves to us-gov-west-1 with 3 zones, 35 days of backups and 16 nodes, at $2,152 a month.
4. Under Terraform, pick modules/database/main.tf in **File**.
5. Press **Load a risky change**, then **Check Terraform**. The page reports 7 problems with their fixes, and says the merge is refused.

## What it does

| Part | What it does |
|---|---|
| What runs today | Client and call volume choices, the problem list and the five servers |
| Target and migration plan | Cost, node count, region, backups, six waves and the Terraform files |
| Note for the architecture review | Drafts a short note and says who wrote it |
| Standards check | Reads pasted Terraform of up to 20,000 characters and lists the problems its rules find |

## How the AI is kept honest

A language model, if a gateway is configured, is used for one thing: the review note.

- **Code checks the draft's money and region.** The check looks for the client's region and compares the dollar amounts it recognises with today's and the planned monthly cost. It recognises plain forms only, so swapped amounts, added cents, a unit such as million or a wrong node count get through.
- **The draft has to mention rolling back.** The check looks for the words, so a note that says not to roll back passes it.
- **A failed check shows a fixed template.** The template also appears when a gateway connection is refused or the gateway reports that no model is available, and the page shows a reason. A badly formed gateway address or reply can still cause a server error.

The Terraform and the prices come from plain code, not from the model.

![The standards check on a risky change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contact-center-aws-modernization-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[Sample servers and clients] --> P[Planner]
  A --> P
  P --> T[Terraform root]
  A --> C[Standards check]
  M[Terraform module files] --> C
  A --> N[Review note]
  N -.-> G[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI and Pydantic, served by Uvicorn |
| Infrastructure code | Terraform modules for network, EKS, PostgreSQL, the session cache and the recordings bucket |
| Page | One plain HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The model is optional: set `LLM_GATEWAY_URL` to use one.

```bash
cd projects/contact-center-aws-modernization-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn ccdesk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in. When a gateway is set, pressing **Draft review note** sends it fixed instructions, the client name, region, costs, volume, wave names and a rollback line, plus the address in the request's forwarding header as a visitor id. Pasted Terraform is not sent.
- **Standards check:** a small reader of Terraform blocks. It has rules on inbound ports, database and cache encryption, database zones and public address, backups, written passwords, bucket access blocks, wildcard actions and default tags. The rules are basic text matching, so there are easy ways past them: port ranges starting at 443, IPv6 rules, variables and a second public bucket can all pass. It does not replace `terraform plan` or a policy scanner.
- **Recordings bucket:** the generated root has an import block so the existing bucket is adopted. No Terraform plan or apply was run for this page.
- **Cost:** rounded us-east-1 list prices, also used for the regulated client. The planned cost leaves out, among other things, data transfer, requests, logs, keys, backup copies, node disks, recordings storage and GovCloud price differences.
- **Data:** a fixed list of five servers and nine findings, the same for both clients.
- **Tests:** the generated Terraform against the check, module inputs, the risky sample, unreadable text, backup length, sizing, and drafts with an invented figure or a repeated fact list.
- **Not included:** applying anything to a cloud account, discovering real servers, a compliance assessment.
