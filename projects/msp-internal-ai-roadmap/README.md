# Which internal AI agent do we ship next, and has it earned it?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://msp-internal-ai-roadmap-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A managed service provider looks after IT for clinics, lenders and investment firms. It wants
AI agents for its own staff, but has to choose which to build first and show that each one is
safe on client data. This app ranks the candidates and tests the first one, ticket triage.

**Live demo: [msp-internal-ai-roadmap-demo.tanglement.dev](https://msp-internal-ai-roadmap-demo.tanglement.dev)**

All clients, tickets, volumes and costs are invented.

![The roadmap of use cases by start quarter and yearly value](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/msp-internal-ai-roadmap/docs/main.webp)

## Try it

1. In the roadmap, set **AI engineers** to 3. Start quarters move earlier.
2. Press **Use measured pilot share**. The triage row changes from 70% assumed to a measured share, and the yearly total drops.
3. Press **Clinic chart**, tick **Ask a hosted model for a second opinion**, then **Triage ticket**. The patient name and record number are removed, and the ticket is not sent to a model.
4. Press **Credit union VPN**, keep the box ticked, and press **Triage ticket**. You see the matched article and the model's answer, or a note that none answered.
5. Press **Run the pilot**. The verdict is Hold, with three checks and every ticket listed.

## Screens

| Screen | What it does |
|---|---|
| Roadmap | Ranks nine use cases from Service Desk, Finance, Operations and CXM by value per build week and data readiness, then fits them into quarters |
| Triage one ticket | Removes identifiers, finds the client's articles, and routes the ticket or hands it to a technician |
| Pilot scorecard | Runs 24 labelled tickets and decides whether to expand, hold or stop |

## How the AI is kept honest

- **A measured share can replace the guess.** The pilot counts tickets that were auto-routed with the right queue and priority, and the roadmap recomputes triage from that count. Limit: 24 tickets written for this demo are a smoke test, not a sample of a real desk.
- **Healthcare tickets stay off hosted models.** The server checks the client's rule before any model call. Limit: the rule is one flag per client, not a reading of a contract.
- **Identifiers are removed first.** Emails, phone numbers, long record numbers, known contacts and names after "Patient" or "Member" are replaced. Limit: any other name passes through.
- **Risky tickets go to a person.** Access, security and P1 tickets are not auto-routed. Limit: they are recognised by keywords.
- **The model cannot send a ticket anywhere.** It offers a queue. If it differs from the rules, a technician decides. Limit: when no model answers, the rules answer stands alone.

![The pilot verdict, its three checks and the ticket table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/msp-internal-ai-roadmap/docs/pilot.webp)

The pilot fails its own bar today. The rules get the queue right far more often than the
priority: a stopped calendar is marked P2 where the label says P3.

## Architecture

```mermaid
flowchart LR
  T[Ticket] --> R[Remove identifiers]
  R --> K[Articles for this client]
  K --> G[Routing rules]
  R -. allowed clients only .-> M[Hosted model]
  M -. second opinion .-> G
  G --> O[Auto-route or technician]
  G --> P[Pilot score]
  P --> Q[Roadmap value]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Pydantic |
| Page | One HTML file with plain JavaScript |
| Model | A shared gateway over HTTP, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/msp-internal-ai-roadmap
pip install -e '.[dev]'
pytest -q
uvicorn roadmap.api:app --port 8000
```

Set `LLM_GATEWAY_URL` to an OpenAI-style endpoint to get a second opinion. Without it the page works on rules.

## Technical details

- **Value:** items a month, times minutes each, times share handled, times twelve, at the hourly cost you enter. It is staff time, not cash, and leaves out running cost.
- **Capacity:** each engineer gives eight build weeks a quarter. The rest goes to running what has shipped. A use case with data readiness 1 waits.
- **Privacy:** tickets you type are not stored. Those for allowed clients may be sent to the model after redaction, so do not paste real data.
- **Limits:** twelve model calls a minute per running copy, and 600 characters a ticket.
- **Not included:** no ticketing system is connected, and no answer is written back.
- **Tests:** redaction, article scope, routing holds, the pilot verdict and model rejection.
