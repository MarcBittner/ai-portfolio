# Search Backend Bake-Off for AI Agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://search-eval.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company building an AI agent has to choose how the agent searches. This app runs the
company's own questions through four search methods, compares quality, freshness, speed and
cost, and checks a trial setup before calling it ready.

**Live demo: [search-eval.demo.tanglement.ai](https://search-eval.demo.tanglement.ai)**

The customers, documents and search backends are invented; the backends are simulations.

![Four search backends compared, with the recommended one marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/search-api-eval-for-agents/docs/main.webp)

## Try it

1. Press **1. Scout: which backend wins?** Hybrid + freshness is marked recommended, with a close-call warning, and the trial setup shows ready.
2. Press **2. Devdocs: a close call**. The keyword index is recommended with a margin of 0.042 over the semantic one.
3. Press **3. Regwatch: the config is broken**. The setup is blocked. The diagnosis names a misspelled domain, the two questions that failed and a fix.
4. Press **4. Ask the reference agent**. An answer appears with numbered citations and its sources.
5. Press **5. Show the eval** for the gate and the numbers over all fifteen questions.

## What it does

| Part of the page | What it does |
|---|---|
| Run benchmark | Scores the four backends on one customer's recorded questions |
| Write the case | Puts the recommendation into a short text |
| Generate | Builds a trial setup, checks it, lists risks and writes a handoff if ready |
| Diagnose | For lost results, tries one fix at a time to find the cause |
| Ask | Answers one recorded question from what the backend retrieves, which can be nothing |
| Run eval | Injects faults and checks the diagnosis against them |

## How the AI is kept honest

- **Code does the scoring, the pick and the diagnosis.** A model is used only if you tick the box, to word an answer or the case.
- **A model answer needs a real citation and passes a figure check.** It must cite a retrieved source, and its digits are compared with those in the cited sources. The words are not checked.
- **The model's written case is checked only loosely.** The check looks for one word of the winner's name and for some unexpected figures. A wrong recommendation can pass.
- **A backend that misses a limit is not picked while another one fits.** The limits are latency, monthly budget and recall. If none fits, the best score is still named.
- **A trial setup is ready only when five checks pass.** Latency and cost come from declared profiles, not measurements.

![A blocked setup with the misspelled domain and the proposed fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/search-api-eval-for-agents/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  N[Discovery notes] --> Q[Limits and trial setup]
  D[Invented documents] --> B[Four simulated backends]
  Q --> V[Five checks] --> H[Handoff or diagnosis]
  B --> S[Scores and pick] --> V
  B --> A[Cited answer] -->|if ticked| M[Model gateway] --> C[Citation and figure checks]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| API | FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Data | Documents and questions written into the code |
| Model | A gateway set with `LLM_GATEWAY_URL`; built-in text without it |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No model or key is needed.

```bash
cd projects/search-api-eval-for-agents
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve     # port 8031 unless PORT is set
```

## Technical details

- **Backends:** a keyword index (BM25), a semantic one that expands concepts from a word list, a rank-fused hybrid that favours recent pages, and a title-only stand-in for a search results API.
- **Close call:** shown when the margin over the runner-up is under 0.06, which happens for all three customers here.
- **Eval:** the expected winners were labelled after the first run and some customers accept several, so that gate line proves little.
- **Privacy:** ticking the box can send the question and retrieved text, or the benchmark figures, to the model gateway with the visitor's network address.
- **Not included:** a connection to any real search service, uploads of your own questions, or a database.
