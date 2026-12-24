# Scorecard for each step of a RAG agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rag-step-scorecard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A team running an agent that answers from documents needs to know which step a change broke, not only that answers got worse. This app scores five steps over 30 labelled questions about operations runbooks, and blocks a version when a step's pass rate drops by more than 5 points.

**Live demo: [rag-step-scorecard.demo.tanglement.ai](https://rag-step-scorecard.demo.tanglement.ai)**

The runbooks and questions are invented.

![The step table with the cheaper version blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rag-step-scorecard/docs/main.webp)

## Try it

1. The page opens on **v1-prod**. Read the step table, then click the failed question q28. All five steps fail, starting with the first.
2. Press **v2-cheap**. Cost per 1,000 runs drops to $0.138 from $1.956, and the gate shows BLOCKED with each step that got worse.
3. Press **v3-tuned**. The gate shows SHIP, and the q28 trace now passes.
4. In the trace, press **Run generate on a real model**. With a model's answer you see whether it states the expected fact. With no gateway, a note says no model answered.

## What it does

| Part | What you get |
|---|---|
| Version buttons | Three versions of the agent, each with end-to-end pass rate, p95 latency and cost |
| Per step | Pass rate, first failures, p50, p95 and cost for plan, retrieve, rerank, generate and verify |
| Trace | One question through the five steps, with time, result and reason for each |
| Questions | The 30 questions, failures listed first |

## Why it is built this way

- **A score for each step.** The table also counts the runs whose first failing step it was, including runs that passed overall. A later step may fail because an earlier one did.
- **Code decides pass or fail.** Each step has a fixed rule against a labelled target. The answer rule looks for the expected words, so a wrong answer that contains them passes.
- **One gate, on the page and as a command.** It blocks a step pass rate drop of more than 5 points, or end-to-end p95 or cost up by more than 20%. It does not compare single questions.
- **The scorecard repeats exactly.** Retrieval, reranking and checks run as code. The answering model is a stand-in that quotes a document, latency is simulated and prices are illustrative.
- **The live call stays out of the score.** It shows one answer from a real model and changes no number.

![The five steps of one question, each with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rag-step-scorecard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[rag-gate command] --> S[scorecard.py: roll up and gate]
  A --> S
  A --> P
  S --> P[pipeline.py: five steps]
  P --> D[data.py: runbooks and questions]
  A --> L[llm.py]
  L -->|if configured| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | one static HTML file |
| Retrieval | BM25 written in `pipeline.py` |
| Data | Python lists in `data.py`, no database |
| Metrics | text format at `/metrics`, with alert rules in `deploy/` |

## Run it

You need Python 3.11 or newer.

```bash
pip install -e ".[dev]"
uvicorn rag_steps.api:app --port 8080
```

Open http://localhost:8080. For the live button, set `LLM_GATEWAY_URL` to a gateway that answers `/v1/chat/completions` without a key.

## Technical details

- **Privacy:** the live button sends the gateway, if set, the question, its context documents, a fixed instruction and an `x-visitor-id` header cut to 64 characters.
- **Limits of the live call:** 60 output tokens and a 45 second socket timeout. A reply with null content makes the request fail.
- **Data:** 16 runbooks and 30 questions.
- **Command:** for v2-cheap, the `rag-gate` command prints the comparison and exits 1.
- **Tests:** `pytest -q`.
- **Not included:** a vector index, a database, sign-in, traces from a running agent.
