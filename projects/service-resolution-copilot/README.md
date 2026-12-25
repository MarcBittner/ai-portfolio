# Service resolution copilot

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://service-resolution-copilot.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Support staff lose time hunting for how a similar fault was fixed before. This app
finds resolved cases for a new ticket, drafts a reply that cites them, and hands
unclear tickets to a person.

**Live demo: [service-resolution-copilot.demo.tanglement.ai](https://service-resolution-copilot.demo.tanglement.ai)**

All products, cases, tickets and people are invented. Actions are simulated.

![A ticket with personal details masked and a cited reply](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-resolution-copilot/docs/main.webp)

## Try it

1. Press **1 Clean match with PII**. The email, phone, account and name are masked, the reply cites a case and the result shows how it was checked.
2. Press **3 Not in the case base: abstain**. No case is close enough, so a person picks it up.
3. Press **4 Safety words: escalate**. The ticket is routed to a technician without a drafted fix.
4. Choose ChillPro 400, type "The unit shows E34 and there is frost" and press **Resolve ticket**. A technician visit waits for approval.
5. Press the "approve as agent" button, which is refused, then "approve as team lead".

## What it does

| Part of the page | What it does |
|---|---|
| Pick a sample ticket or write your own | Takes the ticket text and product |
| Result | Shows answer, abstain or escalate, the closest cases and the reply |
| Proposed actions | Shows what was applied and what waits for approval |
| Evaluation | Scores retrieval, abstention, redaction and the reply check |
| Audit trail | Lists tickets and decisions, each with a chained hash |

## Why it is built this way

- **A model reply is checked before it is shown.** It must cite a retrieved case, and a failed citation or digit check shows a template. Limit: a number that ends a sentence, or is written as words, can pass, and the steps themselves are not checked.
- **A weak match goes to a person.** Unless the top case matches an error code in the ticket, it is answered only if that case covers half of the weighted terms. Limit: error codes are matched in capitals only.
- **A technician visit needs the team lead role.** The agent role cannot approve it. Limit: the role is whichever button you press, with no login.

![A safety ticket escalated to a technician](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-resolution-copilot/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Ticket] --> R[Mask personal details]
  R --> S[Keyword and vector search, then rerank]
  S --> D{Answer, abstain or escalate}
  D -->|answer| M[Model or template reply]
  M --> C[Citation and number check]
  C --> A[Actions and approval]
  D -->|other| H[Person]
```

## Stack

| Part | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Search | BM25 and hashed word vectors written in the project |
| Page | One static HTML page with a small script |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. No model or key is needed.

```bash
cd projects/service-resolution-copilot
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q && python -m copilot.evaluate
uvicorn copilot.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Data:** 24 resolved cases across six products and 24 labelled tickets, all written by hand.
- **Safety:** the safety word list is short and can miss a phrase.
- **Privacy:** emails, account numbers, phone numbers and some self-introductions are masked by patterns before search and the model. Patterns miss things, so do not type real data.
- **Sending:** actions are only marked in memory. Nothing is actually sent.
- **Memory:** tickets and the audit trail are kept in memory for up to 50 browser sessions.
- **Eval:** a small set that guards against regressions. It runs without a model and is not a measure of accuracy in use.
- **Search:** the vector side is a stand-in for an embedding model and a vector database.
- **Not included:** a real ticket system. The record shown for one is a preview.
