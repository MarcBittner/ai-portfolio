# Cloud setup files for a new storefront brand

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-brand-landing-zone.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A company with several online storefronts wants to add another, and someone has to write the
cloud accounts, deploy settings and alerts for it. You describe the brand in plain words, the
app checks the request against fixed rules, and writes those files for review.

**Live demo: [multi-brand-landing-zone.demo.tanglement.ai](https://multi-brand-landing-zone.demo.tanglement.ai)**

The company, brands and traffic are invented. Nothing touches a real cloud.

![A request read into fields, with the gate results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-brand-landing-zone/docs/main.webp)

## Try it

1. Keep **New brand, passes** selected and press **Plan it**. A table shows each value and whether the model, the parser or a default supplied it. The gates pass.
2. Press **Sync with Argo CD (simulated)** before approving. It is refused.
3. Press **Approve**, then the sync button again. The log lists the proposal, the approval and the sync, each with a hash.
4. Press **Risky ask, blocked**, then **Plan it**. The gates block the target, the budget and the forbidden requests, with reasons.
5. Under Checkout SLO alerts, press **Payment provider timeouts after a deploy**, then **Three-minute blip, already recovered**. The first pages someone and the second raises no alert.

## What it does

| Part of the page | What it does |
|---|---|
| Ask for a brand | Reads a request into brand, environments, region, availability target, budget and card payments |
| Gates | Checks region, target, budget, card-data account and forbidden requests |
| Approval and sync | Approval of a blocked plan is refused; sync is simulated |
| Generated files | Terraform, Argo CD sets, burn-rate rules and a pipeline |
| Checkout SLO alerts | Runs invented incidents through the alert rules and writes a note |
| Eval | Scores the parser, gates and alerts on hand-written cases |

## How the AI is kept honest

A model is optional. It reads the request and words the incident note. Without one, a parser and a plain list of facts are used.

- **The request has to back a model's values.** A value is checked against the request text and the parser before it is used. The limit: the check is a loose text match, so a region can pass as a fragment of another word, and an odd reply can cause an error.
- **Gates are code.** They check the fields and search the request for forbidden phrases. The limit: only those phrases are found. "Let anyone on the internet read the bucket" passes.
- **Files are filled from the checked values.** String templates write them. The limit: the brand name and region can come from the model.
- **The model's note is checked for digits.** A note with a digit run that the computed facts lack gives way to the facts. The limit: the check does not read meaning, and words, symbols, commas or a leading decimal point can slip a wrong figure through.

![A burn-rate alert with its rules and note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-brand-landing-zone/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  R[Request] --> P[Parser]
  R -.->|optional| M[Model reading] --> C[Text match]
  P --> I[Checked fields]
  C --> I
  I --> G[Gates] --> A[Approve] --> S[Simulated sync]
  I --> F[Generated files]
  B[Burn-rate table] --> F
  B --> E[Alert check] --> N[Note]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Data | Python code and memory |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer. No key is needed. The last command starts the server at http://127.0.0.1:8080.

```bash
cd projects/multi-brand-landing-zone
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest -q
.venv/bin/python -m landingzone.evaluate
.venv/bin/uvicorn landingzone.api:app --port 8080
```

## Technical details

- **Alerts:** `burn.py` holds one table of windows and factors, used by both the alert rules it writes and the page's own check.
- **Cost:** the estimate is a rough fixed figure for each environment, with an addition for card payments. It is not a quote.
- **Files:** they are a skeleton, with no state backend. They have not been applied to a cloud account.
- **Approval:** the approver is free text with no sign-in.
- **State:** plans and logs are held in memory, and a limited number of page loads is kept.
- **Eval:** the cases are small and hand-written, and score no model.
