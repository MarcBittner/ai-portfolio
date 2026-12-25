# Security issues triage desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-issues-triage-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Whoever runs a security issue board spends the week ranking new findings, sending back
thin tickets and chasing late ones. This app does that work from written rules, and lets a
language model put the result into words.

**Live demo: [security-issues-triage-desk.demo.tanglement.ai](https://security-issues-triage-desk.demo.tanglement.ai)**

The twelve tickets are invented, and the board date is fixed at 2026-12-01.

![The board with counts by tier and the ticket list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-issues-triage-desk/docs/main.webp)

## Try it

1. On **Board**, press the row SEC-104. It has no root cause, no acceptance criteria and no owner.
2. Open **Triage a finding** and press **Triage (code only)**. The public bucket sample scores 100 out of 100, and the reporter's Medium is raised to Critical.
3. Open **Analysis gate**, choose SEC-112 and press **Check the gate**. All four required items fail.
4. Open **Escalation and hygiene**. Each escalation names its trigger and who receives it, and SEC-101 and SEC-104 show as possible duplicates.
5. Open **Monthly rollup** and press **Build and phrase (model)**. The label under the text says whether a model or the template wrote it. This can take a minute.

## Screens

| Screen | What it does |
|---|---|
| Board | Ticket counts, including open by tier and closed on time, and the tickets with their tier and score |
| Triage a finding | Scores a sample finding on five dimensions and gives a tier and due date |
| Analysis gate | Checks a ticket for root cause, remediation, impacted systems and acceptance criteria |
| Escalation and hygiene | Late, unaccepted and silently moved tickets, possible duplicates, missing fields |
| Guardrails | Open cloud tickets matched to a preventive rule |
| Monthly rollup | A short summary of the ticket counts and active escalations |

## How the AI is kept honest

- **Code decides, the model phrases.** Scores, tiers, due dates, gate results and escalations are computed before the model is asked. The model returns only text. The limit: that text may still describe the result badly, for example calling a Low finding critical.
- **Drafts get a basic number and ticket id check.** A draft with a new run of digits, or a new id written like SEC-104, is rejected. The page then shows the template text and the reason. The limit: numbers in words, decimals built from known digits, ids in lower case and real numbers in the wrong place can pass.
- **The label says who wrote it.** Text is marked as drafted by the template or by a model, with the gateway's description of the model when it sends one. The limit: it repeats what the gateway reports.
- **The desk works without a model.** If no gateway address is set, or the gateway cannot be reached, the template text is used. The limit: a reply in an unexpected format makes the request fail.

![A triage result with five scores, the tier and the due date](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-issues-triage-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Single HTML page] --> A[FastAPI routes]
  D[Invented tickets] --> R[Rubric and checks]
  A --> R
  A -->|optional| G[Model gateway]
  G --> C[Number and id check]
  C --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, pydantic, uvicorn |
| Page | One static HTML file |
| Data | Sample tickets held in the code |
| Model | An HTTP gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/security-issues-triage-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn triagedesk.api:app --port 8000
```

Then open http://localhost:8000 in a browser. For model text, set `LLM_GATEWAY_URL` to a chat completions server before starting.

## Technical details

- **Score:** exploitability, blast radius, data sensitivity, audit linkage and control gap, each scored up to 3, weighted 3, 2, 2, 2 and 1, then scaled to 100.
- **Tiers:** Critical from 85, High from 60, Medium from 35, Low below. Due in 7, 30, 90 or 180 days.
- **Exposure:** an internet-facing finding raises exploitability one step and an isolated one lowers it, within 0 to 3.
- **Gate:** simple tests of length, listed items and key words. A well-worded but wrong ticket can pass.
- **Escalations:** an overdue Critical goes to the sponsor, a due date moved without a reason to assurance leadership, and another overdue ticket, or one still marked handoff-ready and unaccepted after more than 5 days, to the assignee's manager.
- **Duplicates:** open tickets whose title words overlap by 0.6 or more.
- **Privacy:** the server adds no database or stored input. With a gateway set, the model buttons send ticket or board details to it with a visitor address, except for a ticket that already passes the gate.
- **Not included:** a link to a real issue tracker, sign-in, or editing tickets.
