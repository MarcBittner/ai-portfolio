# A release gate that notices hand edits

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multicloud-release-drift-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

One product often runs in several places, and someone fixes a problem by hand in one of them.
From then on the code no longer describes what is running. This app reads what Terraform says
differs, decides whether a release may go ahead, and suggests which edit explains the errors.

**Live demo: [multicloud-release-drift-gate.demo.tanglement.ai](https://multicloud-release-drift-gate.demo.tanglement.ai)**

Environments, logs, metrics and restore dates are invented sample values.

![A held release with its reasons and drifted settings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-release-drift-gate/docs/main.webp)

## Try it

1. Read the card that opens, for the GCP environment. It shows HOLD, the reasons, a likely cause and the drifted settings.
2. Press the AWS SaaS tab. Only a tag differs, so it shows PROMOTE.
3. Press the Customer VPC tab. A database was opened to the internet and backup retention was cut.
4. Press **Reject** or the Approve button. The change record gains a row, and nothing is executed.
5. Press **Fill with the on-prem sample**, then **Check this plan**.

## What it does

| Part of the page | What it does |
|---|---|
| Environment tabs | Verdict, reasons, next step, error budget, restore age and drift table |
| Likely cause | For a held release with drift and log lines, a suggested drifted setting |
| Your own plan | Checks pasted plan JSON from `terraform show -json`, with optional log lines |
| Change record | Approvals and rejections in a hash-chained list |
| How good is the model at this? | Keyword rules now, and a recorded model run, on labelled incidents |

## How the AI is kept honest

A model is optional. It suggests which drifted setting explains the logs, can cite log lines and give a reason.

- **Code decides promote or hold.** Blocking drift, a burning error budget or an old restore test holds the release. The limit: a pasted plan is judged with a healthy budget and a restore tested today unless you send another age.
- **The ids in a pick are checked.** A plain unknown drift id or log line gives way to the keyword rule. The limit: the explanation is not checked, a real id can be the wrong one, and a malformed reply can cause an error.
- **The page says who picked.** It names the model tier, or says keyword rules were used. The limit: a keyword match is weak, and the scorecard shows misses.
- **The proposed step is worked out again on approval.** The server does not take it from the browser. The limit: the approver is free text with no sign-in.

![The model scorecard and change record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-release-drift-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Terraform plan JSON] --> D[Classify drift] --> G[Gate]
  S[Error ratios and restore age] --> G
  G -->|hold| T[Model pick or keyword rule]
  L[Log lines] --> T
  G --> A[Approve or reject] --> C[Change record]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Infrastructure | Terraform module and roots in `deploy/terraform` |
| Model | Optional, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. No key is needed. The last command starts the server at http://127.0.0.1:8080.

```bash
cd projects/multicloud-release-drift-gate
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/ruff check src tests
.venv/bin/python -m pytest -q
.venv/bin/uvicorn release_gate.app:app --port 8080
```

## Technical details

- **Drift classes:** rules on resource type and attribute name in `drift.py` mark a change as blocking, review or info.
- **Error budget:** burn-rate pairs over short and long windows, with the limits in `slo.py`.
- **Sample plans:** the on-prem plan was captured from Terraform. The cloud plans are written by hand in its format.
- **Pipelines:** `deploy/ci` holds GitHub Actions and GitLab templates that share `gate.sh`. They have not been run against real accounts.
- **Change record:** in memory, limited in length and lost on restart.
- **Not included:** no sign-in, and nothing is applied to any cloud.
