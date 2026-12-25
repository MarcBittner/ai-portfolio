# Service desk triage for IT tickets

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://jsm-service-desk-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

IT support teams lose time reading each request, sorting it and chasing approvals. This app
reads an employee's message, sets its type, queue, priority and response target, and suggests
a help article and a reply.

**Live demo: [jsm-service-desk-agent.demo.tanglement.ai](https://jsm-service-desk-agent.demo.tanglement.ai)**

The company, people and devices are invented. No ticket system is called.

![A triaged ticket with its priority, queue and help article](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/jsm-service-desk-agent/docs/main.webp)

## Try it

1. Press **VPN down for a whole office**. The ticket is rated P1 for Network & Access, with a help article and a proposal to open a problem record.
2. Press **Change: approval step in a workflow**, then **Approve**. It is refused, because the approver box holds the requester. Type randy in that box and press **Approve** again.
3. Press **Printer jam with an injection attempt**. The page says that instruction-like text was ignored, and the ticket is rated P4.
4. Press **Run audit**. Five asset record problems appear, each with a search query.
5. Press **Run eval**. It reports type, queue and priority on 14 labelled tickets.

## What it does

| Part | What it does |
|---|---|
| Employee message | Takes a message and a reporter name; press **Triage** |
| Ticket result | Shows type, service, priority, queue and the response and resolution targets |
| AI second opinion and reply | A model names a ticket type and drafts a reply |
| Change approval | Change tickets wait for a member of a three person change board |
| Generated rule and payloads | Shows the automation rule, request body and webhook body prepared for a ticket system; they are not sent |
| Queue and SLA clocks | Lists tickets with priority and time target state; new tickets stay on track, only built-in past tickets can show as late |
| Asset data quality | Finds owners who have left, shared devices with no owner, stale devices, duplicate serials and missing service links |

## How the AI is kept honest

- **Code sets type, queue, priority and response targets.** It uses keyword lists and an impact by urgency table. The limit: words outside the lists are missed, so a message can be rated too low.
- **The model's second opinion does not change the ticket.** The page shows the type it read from the reply. The limit: a reply naming two types can be read wrongly, and the model sees only a short summary of the message, at most 100 characters.
- **A reply built on a help article names that article.** If the model leaves the article number out, the app adds it. The limit: the model's wording is not checked against the article.
- **Sentences with known command phrases are left out before routing.** Examples are "ignore previous instructions" and "mark this P1". The limit: it is a short fixed list, so other wording is read as normal text.
- **The approval step checks the typed name.** It refuses the reporter's name and names outside the three on the board, and a decision is final. The limit: there is no sign-in, anyone can type a board name, and a reporter name typed with an extra space is not matched.

A listed security word, such as "phish" or "clicked a link", sends the ticket to Security
Operations at P1, unless it sits in a sentence that was left out.

![A change ticket approved by a board member after the requester was refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/jsm-service-desk-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  M[Message] --> R[Keyword rules and priority table]
  R --> T[Ticket in memory]
  T --> A[Help article search]
  T --> C[Change approval]
  T --> G[Model opinion and reply]
  A --> G
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | One static HTML page |
| Model | Optional, through a shared gateway set by `LLM_GATEWAY_URL` |
| Search | Word weighting over eight help articles |
| Tests | pytest and labelled tickets |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/jsm-service-desk-agent
pip install -e ".[dev]"
pytest
PYTHONPATH=src python -m jsm_agent.evaluate
PYTHONPATH=src uvicorn jsm_agent.api:app --port 8080
```

Open http://localhost:8080 in a browser. Without `LLM_GATEWAY_URL` the reply is a written template and the page says so.

## Technical details

- **Privacy:** the ticket queue is shared by the visitors of one server, so others can see a summary of your ticket, up to 100 characters. Type invented text only.
- **Model data:** that summary of the message and the visitor's network address go to the model gateway.
- **Limits:** messages of 3 to 600 characters. Tickets are held in memory, a restart clears them, and `POST /api/reset` clears them for everyone.
- **Data:** services, help articles, assets and past tickets are written into the code.
- **Tests:** the labelled tickets were written to match the rules, so they catch changes in behaviour and do not measure a model.
- **Not included:** sign-in, a real ticket or asset system, and sending any webhook.