# Azure AI advisory desk for partners: will it work, and what will it cost?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://azure-ai-partner-advisory-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A technology partner asks whether an AI idea will work for their customer and what it will
cost each month. This desk runs a short feasibility check, prices three Azure designs and says
when to bring in a specialist. It is for the person who advises those partners.

**Live demo: [azure-ai-partner-advisory-desk-demo.tanglement.dev](https://azure-ai-partner-advisory-desk-demo.tanglement.dev)**

The partners, cases and figures are invented.

![A supplier invoice case with its verdict, suggested design, monthly cost and checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-ai-partner-advisory-desk/docs/main.webp)

## Try it

1. On **Assess a solution**, keep **Read supplier invoices into Business Central**. The verdict is **Feasible with conditions** and the cost card reads $133 a month.
2. Open **Sizing inputs**, set **Document pages per month** to 20000 and press Tab. The cost card moves to $306 a month.
3. Press **Draft explanation**. You get a short note with a line under it saying who wrote it.
4. Press **Agent that posts journal entries on its own**. The verdict turns to **Hand to a specialist**, and the **Specialist handover** note says who to bring in.
5. Press **Ask a question**, then **Can we move a mainframe to quantum computers?**. No guidance note matches, so the desk says to hand it over.

## Screens

| Screen | What it does |
|---|---|
| Assess a solution | Four partner cases, editable sizing and prices, a verdict, checks, three priced designs, capacity, a customer note, and a handover note when a check names a specialist |
| Ask a question | Searches short guidance notes and drafts an answer that cites them |

## How the AI is kept honest

- **Rules decide the verdict and the price.** `assess.py` and `cost.py` are plain code, and the model is asked only to write text. Limit: the rules cover the risks written there, not a full design review.
- **An answer has to cite a note it was given.** With no bracketed number, an unknown note number or a new number in ordinary digits, the note text is shown instead. Limit: one good citation is enough, "[7, 8]" is not read as a citation, and sentences are not checked against the note.
- **Weak matches get no model call.** If the keyword search scores under its floor, the desk asks for a specialist. Limit: a question worded very differently from the notes can be missed.

![The journal entry case, stopped for a specialist review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-ai-partner-advisory-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Feasibility rules]
  A --> C[Cost model]
  A --> S[Keyword search over notes]
  A --> M[Model gateway over HTTP]
  M --> K[Checks on the draft]
  K --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic |
| Page | HTML, CSS and JavaScript with no build step |
| Search | BM25 keyword ranking, written in `notes.py` |
| AI | A chat completions service whose base address is `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` no model is called.

```bash
cd projects/azure-ai-partner-advisory-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn advisorydesk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Prices:** round planning figures in USD, shown on the page and editable. They are not a quote.
- **Cost model:** 21 working days a month, 4,000 input and 500 output tokens a request, peak load three times the average. Build work and tax are left out.
- **Designs:** Copilot Studio agent, Foundry agent with AI Search, and Document Intelligence with Logic Apps. The suggestion is the cheapest one that fits the kind of job. The desk calls no Azure service.
- **Privacy:** no database. With a gateway set, it is sent an instruction, the cookie id and either your typed question with matching notes, or the case question with the verdict, design, costs and conditions.
- **Model failures:** a refused connection to the gateway gives the built text, within the request limit.
- **Tests:** they cover the specialist verdict, the suggested design, price edits, some of the draft checks and the unmatched question.
