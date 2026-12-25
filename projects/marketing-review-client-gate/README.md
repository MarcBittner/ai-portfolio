# Marketing Review Release Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://marketing-review-client-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A change to an AI that checks fund marketing can help on average and still miss something one client depends on. This app scores each proposed change client by client, under that client's rules, and blocks the release if one of them gets worse.

**Live demo: [marketing-review-client-gate.demo.tanglement.ai](https://marketing-review-client-gate.demo.tanglement.ai)**

All firms and documents are invented.

![A change blocked although the average improves, with the failing client and the missed cases](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketing-review-client-gate/docs/main.webp)

## Try it

1. Open the page. **Quieter prompt** is already selected and the verdict is "BLOCKED". Precision for all clients goes from 73% to 100%, but recall falls from 100% to 88%. Calder Street Capital fails.
2. In that client's row, press "Open C1". The review box says "No violations flagged." and, below it, that production also flags `NET` (a gross return with no net return).
3. Press **Narrower fix**. The verdict is "SHIP: every client passes".
4. Press **Narrower fix on a cheaper provider**. The scores match step 3 and the cost per review drops from $0.041 to $0.013, yet it is blocked: that client's data rules do not allow the provider.
5. Under **2. Review a marketing piece**, type your own text and press **Ask the live model**. It shows kept findings, discarded ones with the reason, and a warning if the model missed a judgement rule that production flags. `PERIODS` and `PASTPERF` are not compared.

## What it does

| Part | What it does |
|---|---|
| Test a change before it ships | Runs one proposed prompt or provider change over the labelled pieces and shows the verdict per client, with the reasons |
| Review a marketing piece | Reviews one piece, an example or your own text of 10 to 2000 characters, for the chosen client and prompt version |
| Ask the live model | Sends the piece to a language model and filters its answer |

Clients: Harbor Ridge Funds, Calder Street Capital and Bluepeak ETFs.

## How the AI is kept honest

- **A model finding needs a rule of this client and a quote found in the document.** The parser keeps one finding per rule. The limit: part of a word is enough to match, and the quote may not support the rule.
- **Each client is scored on its own.** One client with a new miss, lower precision or a disallowed provider blocks the release. The limit: the gate sees only what the 22 labelled pieces contain.
- **Code decides ship or block.** The gate calls no model. Each prompt version is a rule-based stand-in, so the same change scores the same twice. The limit: the scores say nothing about a real model.
- **A provider swap goes through the same gate.** A version that names a provider outside a client's list fails for that client. The limit: the provider is a label in the version table. The app does not inspect where a request goes.

![The live model's answer for a piece, next to what the production check flags](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketing-review-client-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[gate.py: score per client]
  G --> R[review.py: prompt stand-ins]
  G --> D[data.py: rules, clients, labelled pieces]
  A --> R
  A --> L[llm.py: prompt and answer checks]
  L -->|LLM_GATEWAY_URL| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Data | No database: the labelled set is a Python list in `data.py` |
| AI | A chat completions request to a gateway you configure |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or later. Run these from this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn reviewgate.api:app --port 8080
```

Then open http://localhost:8080. For the live model, set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` and picks the model: the app sends no key and no model name.

## Technical details

- **What the model is asked:** only about `GUARANTEE`, `SUPERLATIVE`, `NET`, `TESTIMONIAL` and `HYPOTHETICAL`, and the label list holds the ones the client has.
- **Format:** the model is asked for one line per problem. If no line of the answer has a `|` and it does not start with NONE, the page says none of it is used.
- **Privacy:** the app stores no text. A live review sends your text to the gateway with a visitor id: the request's forwarded address, or else your network address.
- **Data:** clients, rules and labelled pieces are written in the source. Costs are illustrative.
- **The rule check is narrow:** it matches fixed words and patterns. A misspelled "guaranteed" passes.
- **Tests:** they cover three proposed versions' verdicts, the finding filter and the API responses. They do not call a model.
- **Not included:** accounts, review history, file upload, and scoring of recorded model outputs.
