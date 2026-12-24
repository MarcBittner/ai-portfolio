# Azure AI partner advisory desk

[![Live demo](https://img.shields.io/badge/live-demo-brightgreen)](https://azure-ai-partner-advisory-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
![Python](https://img.shields.io/badge/python-3.11-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![Model](https://img.shields.io/badge/model-shared%20LLM%20gateway-6f42c1)

A technology partner asks: will this AI idea work for my customer, and what will it really cost? This desk checks feasibility, prices three Azure designs and says when to bring in a specialist. It is for the person who advises partners on Microsoft Azure and AI.

**Live: https://azure-ai-partner-advisory-desk-demo.tanglement.dev** (the partners and cases are invented)

![a supplier invoice case with its verdict, suggested design, monthly cost and feasibility checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-ai-partner-advisory-desk/docs/screenshot.png)

## Try it

1. On **Assess a solution**, keep **Read supplier invoices into Business Central**. The verdict is **Feasible with conditions** and the cost card reads **$133 a month**.
2. Open **Sizing inputs**, set **Document pages per month** to 20000 and press Tab. The cost card moves to **$306 a month**.
3. Press **Draft explanation**. You get a short note for the business owner, with a line saying who wrote it and whether it passed the checks.
4. Press **Agent that posts journal entries on its own**. The verdict turns to **Hand to a specialist** and a **Specialist handover** note appears with **Copy handover note**.
5. Press **Ask a question**, then **Can we move a mainframe to quantum computers?**. No note covers it, so the desk says to hand it over.

## Screens

| Screen | What it does |
|---|---|
| Assess a solution | Four partner cases, editable sizing, a verdict, feasibility checks, three priced designs, capacity, editable prices, a customer explanation and a handover note |
| Ask a question | Searches short guidance notes and drafts an answer that cites them |

## How the AI is kept honest

**Rules decide the verdict and the price.** `assess.py` and `cost.py` are plain code, and the model is asked only to write text. The limit: the rules cover the handful of risks written there, not a full design review.

**A customer note with a new number is thrown away.** The draft's numbers are compared with the assessment, and it has to contain the verdict's words. Otherwise you see a note written from the figures, with the reason. The limit: a wrong sentence without numbers can pass.

**Answers have to cite the notes they were given.** A draft with no citation, an unknown note number or a new figure is replaced by the note text itself. The limit: a citation shows where to check, not that the sentence follows from it.

**Weak matches get no model call.** If the keyword search scores under its floor, the desk asks for a specialist. The limit: a question worded very differently from the notes can be missed.

![the journal entry case, stopped for a specialist review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-ai-partner-advisory-desk/docs/handover.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Feasibility rules]
  A --> C[Cost model]
  A --> S[Keyword search over notes]
  R --> M[LLM gateway]
  C --> M
  S --> M
  M --> K[Checks on the draft] --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Page | HTML, CSS and JavaScript with no build step |
| Search | BM25 keyword ranking, written in `notes.py` |
| AI | An OpenAI style chat endpoint, set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` the desk writes its text from the figures and notes.

```bash
pip install -e ".[dev]"
pytest
export LLM_GATEWAY_URL=...   # optional
PYTHONPATH=src uvicorn advisorydesk.api:app --port 8080
```

## Technical details

- **Prices:** round planning figures in USD, listed on the page and editable. They are not a quote and can be out of date, so check the current price list.
- **Cost model:** a month is 21 working days, a request is 4,000 input and 500 output tokens, peak load is three times the average. Build work, support and tax are left out.
- **Designs:** Copilot Studio agent, Foundry agent with AI Search, and Document Intelligence with Logic Apps. The suggestion is the cheapest one that fits the kind of job. The desk calls no Azure service.
- **Privacy:** no database. A cookie holds a random id used to limit model calls, at 30 an hour per visitor and 300 an hour in all.
- **Model:** the gateway may answer with a small fallback model. The page shows the label it returns.
- **Tests:** verdicts, the suggested design, price edits, the draft checks and the unknown question case.
