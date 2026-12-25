# Platform request desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-request-pr-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)

A platform team gets requests for access, storage and services, and later has to show who
approved what. This desk sorts the queue, writes the Terraform change from a fixed catalog,
checks it against guardrails and keeps a record of the approval.

**Live demo: [platform-request-pr-desk.demo.tanglement.ai](https://platform-request-pr-desk.demo.tanglement.ai)**

The company, people and requests are invented.

![The intake queue and a request with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-request-pr-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then click REQ-1001 in the queue. It is P1: the billing team asks to write to production card data.
2. Press **Open pull request**. You see the Terraform that would be added, and the check "Card data is read only" fails.
3. Set **Access level** on that request to "Read only" and press **Open pull request** again. The checks pass and it needs Platform and Change board approval.
4. Leave the approver list on "Dana Ortiz", the requester, and press **Approve**: refused. Choose "Platform: Jordan Reyes" and press **Approve**, then "Change board: Robin Shah" and press **Approve**.
5. Press **Merge and record evidence**. A table shows each control and what the record says, and **Download evidence (JSON)** saves it.

## What it does

The app is one page.

| Part | What it does |
|---|---|
| Intake queue | Requests with priority, route and status, and whether the evidence chain is intact |
| New request | A form, plus **Read ticket** to fill it from pasted text |
| Request detail | Triage reason, generated Terraform, guardrail checks, approvals, merge and evidence |

## Why it is built this way

- **A request becomes one module call.** The form offers fixed choices and the generated text names a catalog module. The limit: the request name is typed, and the source path in the text does not resolve from the folder it is written for.
- **The route follows written rules.** Environment and the urgent box set the priority; environment, data class, access level and catalog item set the route. The screen says why.
- **The server holds the gate.** It refuses a merge while a needed approval is missing and refuses the requester's own approval. The limit: the approver is picked from a list, with no sign-in.
- **Evidence records are chained.** Each record carries the hash of the one before it, and the queue checks those links. The limit: a removed latest record goes unnoticed.

![A merged request with its change evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-request-pr-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One web page] --> A[FastAPI routes]
  A --> T[Triage and checks]
  A --> G[Terraform text]
  A --> E[(Requests and evidence in memory)]
  A --> K[Ticket reader]
  K -.optional.-> M[Model gateway]
  G -.uses.-> F[Terraform modules]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file |
| Infrastructure files | Terraform modules for AWS, Azure and GCP |
| Storage | Memory, no database |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8080.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m reqdesk
```

## Technical details

- **Catalog.** Object storage and team access on the three clouds, and a container service with a monitor on AWS only.
- **Ticket reading.** Keyword rules fill the fields they recognise, such as team, item and cloud. With `LLM_GATEWAY_URL` set, a model is asked first and only catalog values are kept.
- **Approvals.** Requests routed as self-service need none. Opening the pull request again clears earlier approvals.
- **Guardrails.** The owner tag is required, storage may not be public, team access may not be full administrator, and team access to production card data is read only.
- **Privacy.** With a gateway set, the pasted ticket text is sent to it.
- **Data.** Shared by all visitors and reset on restart or with the reset button.
- **Not included.** No sign-in, no real pull requests, no applying of Terraform and no ticket system. The audit areas shown beside the evidence are labels, not a certification.
