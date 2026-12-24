# Flight deck document assistant

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flight-deck-document-assistant-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Qwen 2.5 fallback model](https://img.shields.io/badge/fallback_model-Qwen_2.5_3B-615CED)

A pilot needs one answer out of a thick handbook, and needs it to be exact. This app takes a
question, returns the passage from the manuals, and shows the document, revision and page it came
from. When the documents do not cover the question, it says so instead of guessing.

**Live demo: [flight-deck-document-assistant-demo.tanglement.dev](https://flight-deck-document-assistant-demo.tanglement.dev)**

The aircraft (a "KT-70" turboprop) and its documents are invented. **Not for flight use.**

![The hydraulic low pressure checklist with its caution and cited sources](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flight-deck-document-assistant/docs/ask.webp)

## Try it

1. On **Ask**, press **What do I do if hydraulic pressure is low?** The checklist comes back as written, with its caution and the cited page and section.
2. Press **What does alert ENG-47 mean and what should I do?** **What the system did** shows a lookup in the crew alert table, then the checklist that the alert points to.
3. Press **What is the passenger baggage allowance?** It gives no answer, and lists the closest passages for a person to check.
4. Open **Eval gate** and press **Run eval**. You see a pass or fail line and four retrieval setups side by side.
5. Open **Token budget** and press **Replay 5 crew questions** until the badge reads "stopped". Back on **Ask**, tick **phrase the answer with the model** and press the hydraulic question again. The cited passage still comes back and the page says the model was not called. **Reset the day** clears it.

## What it does

| Part | What it does |
|---|---|
| Ask | Answers from a handbook, a flight manual, an equipment list and an operations bulletin |
| How it reads the documents | Shows the same text cut by layout and cut into fixed windows |
| Eval gate | Scores retrieval setups against hand-written questions |
| Token budget | Tracks model spend for the day, warns, then stops model calls |

## Why it is built this way

- **The answer is the document's own text by default.** The model is a choice you tick. Its reply is dropped if it lacks a valid citation or states a number the sources do not contain. These checks do not prove that the wording means the same as the source.
- **It would rather not answer.** When 60% or less of the question's content words appear in the retrieved text, it refuses. This is a word match, so a question phrased very differently from the manual can be refused too.
- **Procedures stay whole.** A checklist or text section is one chunk, with its warnings and cautions pulled out, and a table row is its own chunk. This depends on the documents having that structure.
- **Running out of budget costs the phrasing and keeps the answer.** The budget is checked before a model call, for the largest reply allowed. Token counts are estimates.

![The eval gate comparing four retrieval setups](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flight-deck-document-assistant/docs/eval.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  D[Four invented documents] --> C[Layout or fixed-window chunks]
  C --> S[BM25 and hashed embeddings, then rerank]
  A --> S --> G[Refusal rule]
  G --> E[Cited passage]
  G -->|if ticked and within budget| M[Model gateway] --> V[Citation and number check] --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, one static page |
| Retrieval | BM25 and hashed word and trigram features, fused by rank and reranked |
| Model | OpenAI-compatible gateway with a labelled fallback tier, such as Qwen 2.5 3B |
| Tests | pytest, plus the eval gate as a command |
| Hosting unit | One container with `GET /health` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/flight-deck-document-assistant
pip install -e ".[dev]"
pytest -q
python -m flightdocs.evals                  # exits 1 below the gate
uvicorn flightdocs.api:app --port 8080      # set LLM_GATEWAY_URL to enable the model option
```

## Technical details

- **Tools:** `crew_alert` and `equipment_list` lookups run when the question names a code.
- **Embedding:** the hashed features are a small stand-in that needs no model download.
- **Token budget:** counted per UTC day, 6000 tokens by default (`TOKEN_BUDGET`). It warns at 80% and stops model calls at 100%. Cost is shown at a reference price of $3 and $15 per million input and output tokens. The replay button charges estimates without calling a model.
- **Eval:** 28 hand-written questions, 4 of them unanswerable. The set is small, was written with the documents, and the reranker was tuned against it. The scores compare setups and catch regressions. They do not estimate accuracy on real manuals.
- **Limits:** one budget in memory, shared by all visitors and reset on restart. No streaming, no user accounts, and no real aviation data.
