# Terraform compliance and rollout desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://terraform-compliance-rollout-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A team running health systems in a cloud needs the infrastructure to match its code, pass its
rules and release without outages. This desk finds hand edits, checks the controls and plays a
staged release that can back itself out.

**Live demo: [terraform-compliance-rollout-desk-demo.tanglement.dev](https://terraform-compliance-rollout-desk-demo.tanglement.dev)**

The estate and the release traffic are invented, and no cloud account is touched.

![A blocked pipeline with drift and compliance findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-compliance-rollout-desk/docs/main.webp)

## Try it

1. The page opens with five hand edits ticked. Press **Run drift and compliance pipeline**. The gate is blocked by 5 drift findings and 4 high compliance findings.
2. Press the **Apply** button under each drift finding. Each shows a Terraform snippet, and after the last the gate turns green.
3. Under the release section choose **Canary** and **Error spike appears at 25% traffic**, then press **Run release**. It rolls back at 25% of traffic.
4. Choose **Blue-green** with the same fault and run it. All traffic meets the fault before it rolls back.
5. Press **Reset to all hand edits**, then **Run release**. The gate blocks the deploy.

## Screens

The demo is one page. These are its main buttons.

| Button | What it does |
|---|---|
| Run drift and compliance pipeline | Compares ticked hand edits with the code and lists drift and compliance findings |
| Reset to all hand edits | Ticks the five edits again |
| Run release | Plays a canary or blue-green release with a chosen fault, if the gate is green |

## Why it is built this way

- **The starting estate is read from the Terraform files in `infra/`.** The limit: the files are read at startup, and only the subset of Terraform used here is understood.
- **A release request is blocked while its hand edits leave drift or a high finding.** The limit: the server checks the list of edits the page sends, and trusts it.
- **When the release gate says rollback, traffic returns without a person.** The limit: it is a simulation. A canary step with too little traffic moves on despite a failed check, and a small error rise is promoted with a warning.
- **Compliance findings carry the controls they relate to.** The limit: they cover a short list of rules, and the mapping is written by hand.

![A canary release rolling back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-compliance-rollout-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Terraform files] --> S[Parsed estate]
  H[Ticked hand edits] --> S
  S --> D[Drift check]
  S --> C[Compliance checks]
  D --> G[Gate]
  C --> G
  G -->|green| R[Simulated release]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and Pydantic |
| Front end | One page of plain HTML with its own script |
| Infrastructure code | Example Terraform modules and a rollout manifest |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. Run from the project folder, inside a virtual environment.

```bash
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
uvicorn tfdesk.api:app --port 8080
```

Then open port 8080 on your own machine.

## Technical details

- **Frameworks:** compliance findings cite HIPAA, SOC 2 or ISO 27001 controls. Drift of any severity blocks. Medium compliance findings do not.
- **Pipeline stages:** the drift, compliance and policy results are computed. The format and validate rows always pass, and signing and sync are labels.
- **Privacy:** there is no sign-in. Your ticked edits and choices are sent to the server.
- **Tests:** they cover parsing, drift, findings, the gate, fixes and the release faults.
- **Not included:** real Terraform, cloud, policy engine or delivery tool runs.
