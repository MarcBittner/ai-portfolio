# Hotel Platform Control Tracker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hotel-platform-control-tracker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A hotel software company must prove its security to auditors and to each customer, with much the same proof.
This app maps evidence to controls across three frameworks and answers a security questionnaire from it.

**Live demo: [hotel-platform-control-tracker.demo.tanglement.ai](https://hotel-platform-control-tracker.demo.tanglement.ai)**

The platform, evidence and vendors are invented. The mapping is an illustration, not an audit opinion.

![Evidence, framework scores and the customer questionnaire](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hotel-platform-control-tracker/docs/main.webp)

## Try it

1. Click EV-04, the vulnerability scan. It is out of date, and the controls and answer that use it light up.
2. Press **Re-collect** on it. The SOC 2 and PCI DSS scores go up and question Q5 becomes Yes.
3. Press **Expire** on EV-02, the sign-in export. All three framework scores drop.
4. Click a question and press **Word it with a model**. A note says what happened to the draft.
5. Press **Ask** on the ISO 27001 question already typed in. The page marks it for a person.

## What it does

| Part of the page | What it does |
|---|---|
| Framework scores | Counts controls whose evidence is all current, for SOC 2, PCI DSS 4.0 and GDPR or CCPA |
| Evidence and Controls | Lists each item with its age and the status of each control |
| Questionnaire | Answers nine customer questions from the controls, and marks those that need review |
| Ask your own | Matches a typed question of 3 to 300 characters to one of the nine, or marks it for a person |
| Vendor and contract risk | Compares vendor contracts with the breach notice the company promises |
| Eval | Scores the question routing on a small labelled list |

## How the AI is kept honest

- **Code decides each verdict.** A control counts when its evidence is within its shelf life. The limit: the dates are compared with a fixed day, 1 December 2026.
- **A draft must cite evidence.** Where an answer has evidence, a draft that cites none is replaced by the code's text. The limit: a cited sentence can still be wrong.
- **Unmatched questions are marked for a person.** Routing counts shared keywords, and a tie or no match is not answered. The limit: an uncovered question that shares a keyword can be answered anyway.

![A model draft with its check result and the vendor findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hotel-platform-control-tracker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page sends changed evidence] --> A[FastAPI]
  A --> E[Status and answers in code]
  A --> M[Model gateway, optional]
  M --> V[Draft checks]
  V --> P
  E --> P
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
uvicorn hpct.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to the model gateway to get model wording.

## Technical details

- **State:** the server keeps none of your changes. The page sends which evidence you changed when it needs new figures, an answer or a draft.
- **Privacy:** there is no sign-in. When configured, the gateway gets the question, the code's answer and the visitor's forwarded address.
- **Code:** `data.py` holds controls, evidence, questions and vendors, and `engine.py` holds status, answers, routing and draft checks.
- **Addresses:** the API includes `POST /api/program`, `/api/ask` and `/api/draft`, and `GET /api/eval`.
- **Tests:** they cover evidence moving across frameworks, the draft checks, vendor findings and routing.
- **Not included:** live connectors to real systems, or a database.
