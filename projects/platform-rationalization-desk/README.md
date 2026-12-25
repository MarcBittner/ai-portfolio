# Platform rationalization desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-rationalization-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A technology leader with overlapping business systems has to decide which ones to retire. This
app shows which platforms miss their reliability targets, what a retirement plan saves and
costs, and how many people should approve an AI-written change on each platform.

**Live demo: [platform-rationalization-desk.demo.tanglement.ai](https://platform-rationalization-desk.demo.tanglement.ai)**

All platforms, costs and figures are invented.

![The platform scorecard](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-rationalization-desk/docs/main.webp)

## Try it

1. On the **1. Portfolio** tab, click the CRM-B row. It misses availability, change failure rate and support date.
2. Press **2. AI change policy**. WEB-A is marked frozen for AI changes and CRM-A needs one approver.
3. Press **3. Retirement plan**. The proposed plan retires CRM-B, MW-OLD and WEB-B and is within budget.
4. Press **Finance's ask**. It adds ERP-1, and the plan is marked blocked because that is the only ERP.
5. Press **Proposed plan**, then **Draft the note to the executive team with the model**.

## Screens

| Screen | What it does |
|---|---|
| Portfolio | Nine platforms with cost, availability, change failure rate and support date, and what each one misses |
| AI change policy | Approvers needed per platform, and which platforms are frozen for AI changes |
| Retirement plan | Tick platforms to see saving, migration cost and either a blocker or the budget verdict, then draft the note |

## How the AI is kept honest

- **The code writes the figures first.** Savings, costs and blockers are worked out in plain code, and the model is asked to reword that note. The limit: nothing checks that the reply is a rewording.
- **Stray figures are checked.** Code compares digits in a draft with the plan's totals and rejects a draft with a figure it cannot match. The limit: it misses some forms, lets a right number in the wrong place pass, and can trip on the digit in a platform id.
- **A blocked plan has to be called blocked.** The check looks for words such as "cannot" or "blocked", not for what the sentence means.
- **A rejected draft is shown with its reasons.** The page keeps the code-written note and prints the rejected text under it.

![A retirement plan and its drafted note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-rationalization-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One web page] --> A[FastAPI routes]
  A --> C[Portfolio and approval rules]
  A --> R[Retirement plan]
  R --> N[Code-written note]
  N -.optional.-> G[Model gateway]
  G --> K[Note checks]
  K --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file |
| Data | A list of platforms in code, no database |
| Model | Optional, reached through a gateway |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8080.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn rationalization_desk.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to use a model for the note.

## Technical details

- **Targets.** Availability of at least 99.9%, change failure rate of at most 15%, and vendor support that runs past 2027.
- **Approvals.** A platform meeting its targets needs one human approver, one that misses them needs two. Over the failure target with more than 20% AI-written changes, it is frozen. This is shown as policy; no change system enforces it.
- **Costs.** Each integration to move counts as 45k and 1.5 engineer-weeks, against an 800k budget.
- **Blocking.** A plan is blocked when it retires the last platform of a business area. It still shows the saving.
- **Failures.** With no gateway, or one that answers with an HTTP error or from its offline tier, the code-written note stays and the page says why. Some malformed replies end in a request error.
- **Not included.** No real platform data, no sign-in and no approval workflow.
