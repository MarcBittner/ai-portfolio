# llm-trace: what each model call took and cost

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![OpenTelemetry](https://img.shields.io/badge/OpenTelemetry-SDK-425CC7?logo=opentelemetry&logoColor=white)](https://opentelemetry.io/)

A team that changes a prompt wants to know if answers improved and what they cost.
This app records each step of a request and compares two prompt versions.

There is no live demo: run it on your own machine with the commands under Run it.

The documents, questions and companies in the sample data are invented.

![The page after the guided tour](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-trace/docs/main.webp)

## Try it

1. Open http://127.0.0.1:8041 and press **1 · Run the guided tour**. Both prompt versions run on the sample documents and questions, and one question opens as a waterfall of its steps.
2. Under **Tokens and cost per span**, press a row. **Span attributes** lists what was recorded for that step.
3. In the first list pick **Summarize**, keep **v1**, pick a document and press **Run**. The new request opens in the waterfall.
4. Press **download OTLP/JSON** to get the stored traces as one file.

## What it does

| Part of the page | What it shows |
|---|---|
| Guided demo | The tour button and a form for one request |
| Latency and cost | Middle (p50) and slow (p95) latency, cost per request, token totals |
| Prompt versions | v1 against v2 for summaries and for questions, with a quality score |
| Traces | A list of requests; press one to open it |
| Span waterfall | The recorded steps of one request and how long each took |
| Tokens and cost per span | Input and output tokens, billed cost and list cost |
| Span attributes | The recorded fields of the step you picked |
| Engine diagnostics | Whether Ollama answers, and whether a paid or OpenRouter key is set |

## Why it is built this way

- **Model calls are recorded as spans.** A question makes two calls, one to turn it into search words and one to answer, with a search step between them. Each call records model, tokens, finish reason, latency and cost, under GenAI convention names plus a few of the app's own. The limit: a failed provider try gets no span of its own, and a live reply with no text can break the request. A span keeps a short hash of the template (empty for the search-word call) and the first 200 characters of the output, which can repeat typed text.
- **A step's latency says where it came from.** The built-in offline model is not a real model, so its latency is worked out from token counts and marked "simulated". A real provider's call is timed and marked "measured". The limit: the search step is marked simulated even then. The request total, p50, p95 and token counts carry no mark.
- **A prompt change is scored, not argued.** The compare step runs v1 and v2 over the same gold set and reports latency, tokens, cost and token overlap with a hand-written answer. The limit: word overlap is a rough measure and does not check meaning.
- **It runs with no key.** The offline model works by fixed rules, so each version's scores and token counts repeat from run to run. The limit: those scores measure this harness, not how a real model would do.

![One request as a waterfall with its span fields](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-trace/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> R[Request pipeline]
  R --> M[Model router]
  R --> S[BM25 search]
  M --> O[Offline model]
  M -.->|provider auto| L[Ollama or a keyed API]
  R --> E[OpenTelemetry spans]
  E --> K[(In-memory store)]
  K --> A
```

## Stack

| Layer | Used |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Tracing | OpenTelemetry SDK with an exporter written for this app |
| Search | BM25 written in the project |
| Page | One HTML file with its own script, no framework |

## Run it

You need Python 3.11 or newer with the `venv` module.

```bash
./run.sh setup
./run.sh test
./run.sh demo    # prints the v1 against v2 table
./run.sh serve   # http://127.0.0.1:8041
```

## Technical details

- **Privacy:** there is no sign-in. Whoever can reach the server can read stored traces, including output previews, and the offline model's output can repeat text that was typed in.
- **Cost figures:** the list cost prices the tokens at claude-haiku-4-5 rates ($1 in, $5 out per million). The billed cost uses a table with two models; a model outside it shows as zero.
- **Providers:** the page uses the offline model. A request to `POST /run` or `POST /compare` with `"provider": "auto"` can reach Ollama or a paid key, and neither route asks who is calling, so do not expose a server with keys set.
- **Limits:** the store keeps 200 traces in memory and a restart empties it. Typed text is capped at 4,000 characters and a question at 300.
- **Tests:** `./run.sh test` covers span fields, cost arithmetic, provider fallback and bad input. A live smoke suite is skipped by default; `./run.sh smoke` runs it.
