# ai-automation-change-control-desk

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

AI and automation solutions built by an embedded engineer have to pass an enterprise's approvals before they run in production. This desk shows which solutions may be released, what each one is still missing, what fits in the next change window, and how the solutions already live are performing.

**Live:** https://ai-automation-change-control-desk-demo.tanglement.ai (synthetic data; nothing here is real)

## What it shows

- **Solutions.** Six solutions: an ERP order sync, clinical-document intake, a policy question assistant, a ticket-triage agent, invoice matching and lab-order routing. A solution is released only with the approvals that apply to it (API access and integration design, architecture, security, privacy if it handles personal data, quality if the workflow is regulated, a change ticket), passing automated tests above 80% coverage, monitoring, a runbook and a rollback plan. AI solutions also need an evaluation score of at least 0.90 and a human oversight step. Every gap is listed in plain words.
- **Change window.** Pick what enters the next window against 3 change-board slots and 14 support hours a week. Code blocks a plan that includes a solution that is not ready, or that exceeds slots or support hours. A model drafts the note to the change board, and code rejects it if it uses a number or solution that is not in the plan.
- **In production.** Adoption, cycle time, error rate, uptime and evaluation score for solutions already live; anything under a floor is flagged.

## Try it (about 3 minutes)

1. Open **Solutions** and click `S2 Clinical-document intake`: tests and evaluation pass, but the privacy review and the change ticket are still open, so it waits.
2. Click `S3 Policy question assistant`: every approval is in, but its evaluation score is 0.87 against a 0.90 floor.
3. Open **Change window**. The proposed plan releases `S1` and `S4`: 100 staff hours a week freed for 9 support hours.
4. Press **Delivery lead's ask**: it is blocked on S2, and it is over the 3 slots.
5. Press **Draft the note** and read the label under it: it says whether a model or the code wrote the text, and whether the checks passed.
6. Open **In production**: the expense-report classifier has slipped below its evaluation floor and has low adoption.

## Why it is built this way

Release decisions in a governed enterprise rest on evidence a reviewer can read: who approved, which tests ran, how the model scored, what watches it and how to roll back. Here those are plain rules anyone can read; the model only words what the rules decided, and a person owns the call.

## Technical details

- Python 3.11, FastAPI, one static page. Data is synthetic and in memory.
- `catalog.py` holds the solutions, the approval and control rules, and the production metrics. `plan.py` computes hours saved, slots, support load and blockers. `llm.py` calls the shared gateway and checks the reply: every number must be one the plan computed, every solution id must exist, a blocked plan must say it is blocked.
- If the gateway is missing, busy, or answers from its offline tier, the page shows the code-written note and says so.
- Endpoints: `GET /health`, `GET /api/solutions`, `GET /api/live`, `GET/POST /api/plan`.
- Tests: `pytest -q`; lint: `ruff check src tests`. Container listens on `$PORT`.
- Not covered: real approval systems, ticketing, authentication, or live monitoring feeds.
