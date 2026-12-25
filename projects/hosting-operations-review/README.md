# Hosting Operations Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hosting-operations-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A home care software business has joined three platforms, run partly on AWS and partly in shared data centres.
This app gives one person the view: missed service levels, risky changes, an incident update and the bill.

**Live demo: [hosting-operations-review-demo.tanglement.dev](https://hosting-operations-review-demo.tanglement.dev)**

The company, services and figures are invented.

![Service levels and change approvals for the invented platforms](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hosting-operations-review/docs/main.webp)

## Try it

1. Press **Reset sample data**. The state aggregator visit feed shows spent, frozen, with the practices it lacks.
2. Under Change approvals, CHG-214 has a greyed **Approve** button with reasons. Type a rollback step and press **Save rollback**. One reason goes, and the spent error budget still blocks it.
3. On the visit clock-in row press **Show alarms** to see two alarms for that target, written as Terraform.
4. Press **Draft status update with AI**. The line under the draft says who wrote it and gives the check result or why a template was used.
5. Press **Add to plan** on the first two savings. The forecast goes from $8,500 over budget to $2,600 under.

## What it does

| Part of the page | What it does |
|---|---|
| Service levels | Shows availability against target, error budget left and missing practices for five services |
| Change approvals | Rates each change, and lets a waiting one take a rollback step and be approved when nothing blocks it |
| Open incident | Drafts a customer update for one invented incident |
| Budget | Compares forecast with budget per platform and applies chosen savings |

## How the AI is kept honest

- **Code computes the budgets and risk.** Budgets, risk, alarms and spend are computed in `rules.py` from the sample data. The limit: the sample data is typed in, not measured.
- **A spent budget blocks approval on the server.** The approve address refuses the change, not only the greyed button. The limit: the screen speaks of reliability fixes, but there is no way to mark a change as one.
- **A model draft is checked before you see it.** It looks for the severity and for words from the impact and next step, and rejects a plain claim such as "it is fixed". The limit: other wording can still claim a fix or add a wrong detail.
- **A template stands in.** When no model is configured or the draft fails a check, a fixed text is shown and labelled. The limit: some malformed gateway replies make the request fail.

![The alarm text, the incident update and the budget after two savings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hosting-operations-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[FastAPI]
  A --> R[Rules in code]
  A --> D[Sample data in memory]
  A --> M[Model gateway, optional]
  M --> C[Draft check]
  C --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, Uvicorn |
| Screen | One HTML page with its own script, no framework |
| AI | An optional model behind a model gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn hostops.app:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to the model gateway to get model drafts.

## Technical details

- **Privacy:** there is no sign-in. All visitors share the same data, and anyone can approve, edit or reset it.
- **Limits:** state returns to the sample on restart. The alarms are text only and are not applied to an AWS account.
- **Alarms:** a fast alarm over one hour and a slow one over six hours, with thresholds worked out from the target.
- **Tests:** they cover the freeze and rollback rules, the alarm thresholds, the savings sums and the draft check.
- **Not included:** live metrics, sign-in, sending messages, real infrastructure.
