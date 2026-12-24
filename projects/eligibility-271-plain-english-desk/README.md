# Dental eligibility replies in plain English

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://eligibility-271-plain-english-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A dental office asks an insurer what a patient is covered for, and the answer comes back as
coded lines. This app turns those lines into the coverage, what is left to use, and next steps
for the front desk.

**Live demo: [eligibility-271-plain-english-desk.demo.tanglement.ai](https://eligibility-271-plain-english-desk.demo.tanglement.ai)**

All data is invented.

![A benefit summary with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eligibility-271-plain-english-desk/docs/main.webp)

## Try it

1. The first case, **Active PPO, deductible partly used**, is open. Press **Run it**. The plan pays 100, 80 and 50 percent for preventive, basic and major work, and the patient quote for a filling is about $56.00.
2. Press **Percent is what the patient pays**, then **Run it**. The reply's 40% is the patient's share, so the plan pays 60% for basic work.
3. Press **Annual maximum without a remaining amount**, then **Run it**. The amount left stays empty and the steps ask for a call to the insurer.
4. Press **Payer rejected the request**, then **Run it**. No summary is proposed, and the reason is shown.
5. Under Bad proposals, press **Report the annual limit as what is left**. It is rejected with the reason.

## What it does

| Part | What it does |
|---|---|
| Cases | Five made-up replies from an insurer |
| 271 response (simplified subset) | The coded lines of the chosen reply |
| Result | For a case with a summary: the proposal, the checks, the steps, then approve or reject |
| Bad proposals | Five wrong answers written by hand, to try against the checks |
| Audit | The latest 50 approvals and rejections, cleared by a restart |
| Eval | The offline evaluation and its result |

## How the AI is kept honest

- **The figures are read again by code.** A proposal whose coverage status, plan shares, deductible left or yearly maximum left differs from the coded lines is rejected. The limit: the wording of its summary is not checked, and false is read as 0.
- **A missing amount stays empty.** When an active plan's reply gives no yearly maximum left, the computed answer leaves it null and asks for a call. The limit: it reads only the few line types listed below.
- **The patient share is turned around.** The reply states what the patient pays, and code reports 100 percent minus that as the plan's share.

![A wrong summary rejected with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eligibility-271-plain-english-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI service]
  A --> D[Segment parser and checks in Python]
  A -->|optional| G[Model gateway]
  G --> D
  A --> M[(In-memory runs and audit list)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one static HTML page |
| State | In memory |
| Model | Optional, through a chat completions endpoint |
| Tests | pytest, plus an offline evaluation script |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/eligibility-271-plain-english-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to the base address of a chat completions gateway that needs no model name or API key to turn on **Ask the model first**.

## Technical details

- **Lines read:** `EB` for status, amounts left and patient share, `AAA` for a rejection and `DTP` 349 for an end date. This is a small invented subset of the X12 271 format, not a full parser.
- **Quote:** an example $200 filling, deductible first, then the basic share, held to the yearly maximum left. It is not a price or a promise of payment.
- **Data:** the replies are written into the code and name no real patient. The app contacts no insurer and writes to no patient record.
- **Tests:** unit tests, and an evaluation that runs each case and each bad proposal.
- **Privacy:** there is no login. All visitors share one audit list. When a gateway is set, **Ask the model first** sends it the coded lines of a case with a summary to write, with the visitor address the request reports.
- **Known fault:** after 200 runs since a restart, new runs share one number and overwrite each other, so an approval can land on another visitor's case.
