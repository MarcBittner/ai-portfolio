# Library help assistant that checks its own numbers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://library-assistant-rag.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Library patrons ask about renewals, fines and opening hours, and a wrong figure from a chatbot causes real trouble at
the desk. This assistant answers from the library's own articles, shows which ones it used, and checks the figures a
model writes against them.

**Live demo: [library-assistant-rag.demo.tanglement.ai](https://library-assistant-rag.demo.tanglement.ai)**

The library, its policies and its question log are invented.

![A question answered with a citation and a verification panel](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/library-assistant-rag/docs/main.webp)

## Try it

1. Press **Clean**. A question about renewing a paperback gets an answer with an article id and the matching articles.
2. Press **Computed number**. The fine for a laptop 12 days late is worked out by code and shown.
3. Press **Escalate**. The assistant proposes a note for staff, and you press **Approve** or **Reject**. Approving is simulated.
4. Press **Refuse**. A rule stops the request before any search or model call.
5. Press **Clean**, tick **Simulate a wrong model answer**, then press **Ask**. A made-up citation is dropped, and the wrong number makes the article's own words show instead.

## Screens

| Screen | What it does |
|---|---|
| Ask | Guided questions, your own question, staff override and an audit log |
| Staff: question log | Cleans an invented question log and lists ones it could not match |
| Eval | Scores 56 labelled cases without a model |
| Support runbook | Shows live counters and a runbook |

## How the AI is kept honest

- **Code decides, the model phrases.** Whether to answer, escalate or refuse, and which articles to use, are decided by code. The rules are text patterns, so a request worded another way can get past them.
- **Figures are compared with the sources.** Numbers in the model's sentence are looked up in the articles retrieved, the computed fine and your question. The check can miss some, and does not test that a number is used correctly. Wording without figures is not checked.
- **A missing citation is added by code.** If the model cites no valid article, code attaches the top one and says so.

![A wrong model answer caught and replaced](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/library-assistant-rag/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Q[Question] --> G[Rules]
  G -->|refuse| X[Fixed message]
  G --> S[Article search]
  S -->|weak match or account question| P[Staff note proposal]
  S --> C[Fine calculator]
  C --> M[Model gateway, optional]
  M --> V[Check numbers and citations]
  V --> A[Answer and audit log]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, one static HTML page |
| Search | A ranking written in this project, over 38 articles |
| State | In memory |
| Model | A chat completions endpoint set with `LLM_GATEWAY_URL`, optional |
| Tests | pytest, plus an offline eval in `evaluate.py` |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
python -m libassist.evaluate
uvicorn libassist.api:app --app-dir src --port 8080
```

Then open port 8080.

## Technical details

- **Confidence:** for an answered card, it blends how much of the question the top article covers with its lead over the next one. Below 0.6 an answered card is marked for review.
- **Eval:** 44 cases used while tuning and 12 written afterwards. The held-out set has one search miss. Among other things, the eval fails if disposition accuracy drops below 0.9, the top article is right below 0.85 of the time, or a planted error goes uncaught.
- **What it measures:** the planted errors are a changed number or a made-up citation. It does not measure a live model's mistakes.
- **Privacy:** when a model phrases an answer, the question and article text go to the gateway with the visitor's network address. The audit log is shared by all visitors and kept in memory.
- **Not included:** no sign-in, no account data, no real tickets. Search is by words only, so unusual wording can miss.
