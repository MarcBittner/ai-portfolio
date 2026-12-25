# Incident Commander Desk for a Data API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-api-incident-commander-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

When a web service that developers build on starts failing, someone has to decide fast how bad it is,
what to do first, how often to tell customers and who to wake. This app turns a few signals into that
plan and checks any model's suggestion against written rules.

**Live demo: [data-api-incident-commander-desk.demo.tanglement.ai](https://data-api-incident-commander-desk.demo.tanglement.ai)**

All incidents and signals are invented.

![An incident with its proposal, checks and plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-api-incident-commander-desk/docs/main.webp)

## Try it

1. The first case is already selected. Press **Run it**. You see severity 1, the highest, a rollback, an update every 15 minutes, three roles to page and the checks.
2. Press **Open the incident (simulated)**, or **Reject**.
3. Choose **One tenant is hammering the API** and press **Run it**. The plan limits that one customer's request rate.
4. Under the bad proposals, press **Call an auth outage sev2**. It is rejected with the reason.
5. Choose **Token validation fails after a deploy** and press **Ask the model first**. When the request succeeds, the page says whether the model's answer passed, or why it was not used.

## What it does

| Part | What it does |
|---|---|
| Cases | Four prepared incidents to choose from |
| Incident signals | Failing path, error rate, customers hit, last deploy and busiest customer's share |
| Bad proposals | Five wrong plans you can throw at the checks |
| Audit | Recent approvals and rejections, with time and step count |
| Eval | Runs the four cases and five bad plans through the checks |

## How the AI is kept honest

- **Code works out the answer itself.** Severity, first action, update timing and page list are derived from the signals by written rules. The limit: there are four fixed cases and no way to type your own.
- **A model proposal has to match all four values.** It also needs a summary of 1 to 300 characters. A failed check usually brings up the rule answer with the reason; some oddly shaped replies fail the request instead. The limit: what the summary says is not checked.
- **Code writes the plan steps.** The steps are fixed wording around the checked values. The model's order of the roles can show through.
- **Wrong plans are tried against the same check.** Five are made by hand, such as investigating before rolling back a fresh deploy. The limit: passing them says nothing about mistakes nobody wrote down.
- **Opening the incident is simulated.** Approving a run that is still undecided writes an audit line and pages no one. The limit: there is no sign-in, and after the first 200 runs, new runs get the same id, so a decision can land on another visitor's run.

![A rejected bad proposal with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-api-incident-commander-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[Incident rules]
  A -->|optional| G[Model gateway]
  G --> V[Verifier]
  R --> V
  V --> P[Plan builder]
  A --> M[In-memory runs and audit]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, one static HTML page |
| Data | Cases written in code, runs and audit held in memory |
| AI | An optional chat-completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/data-api-incident-commander-desk
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Open http://localhost:8080.

## Technical details

- **Severity rules:** level 1 when the sign-in path fails for 5% of requests or more, or 100 customers or more see at least 5%. Level 2 when errors reach 2% or customers reach 20. Otherwise level 3.
- **First action:** roll back if the last deploy was within 30 minutes. If not, limit a customer causing 80% or more of errors. If not, add capacity and investigate.
- **Timing:** updates every 15, 30 or 120 minutes for levels 1, 2 and 3.
- **Model:** the request sends no API key and no model name. It carries the rules, the invented signals and the address the request reports for the visitor.
- **Model failures:** a gateway error, an offline-tier reply, or text with no readable JSON object falls back to the rule answer. Some oddly shaped replies make the request fail instead.
- **Privacy:** the audit table is shared by all visitors and is lost on restart.
- **Limits:** this is a decision aid on invented data. It pages nobody and rolls nothing back.
