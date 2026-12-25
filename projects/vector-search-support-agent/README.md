# Vector Search Support Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vector-search-support-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A support engineer hears "search is slow" or "search returns the wrong things" and has to find
out why. This app reruns the customer's query, names the cause from measurements, and tests a fix
before calling it ready.

**Live demo: [vector-search-support-agent.demo.tanglement.ai](https://vector-search-support-agent.demo.tanglement.ai)**

The customers and their search indexes are synthetic.

![A diagnosis in the support channel, with probes and checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vector-search-support-agent/docs/main.webp)

## Try it

1. The first channel is a healthy setup. Press **Reproduce and diagnose**. You see the probes, "No fault found", passing checks and a docs example.
2. When that result is up, pick `#customer-tenants` and press the same button. Only 3 of 10 rows survive a filter applied after the search, and the fix returns 10.
3. Press **Try the obvious fix instead**. On this channel the badge then says "not ready" and the example is withheld.
4. Diagnose `#customer-ranking`, `#customer-helpcenter` and `#customer-latency`: a wrong distance measure, a tokenizer that misses word forms, and a query that fetches too much.
5. Press **Run query** to try your own edit of the query, then open **Eval**.

## Screens

| Screen | What it does |
|---|---|
| Support channel | Customer messages, probes, diagnosis, fix and checks, docs example, risks, plan and draft reply |
| Run query | An editable copy of the customer's query, and the rows it returns |
| Eval | Scores the diagnosis on generated customers |

## How the AI is kept honest

- **Code names the cause.** Ordered rules read the probe measurements. The model guesses from the customer's message alone, and the guess is shown beside the measured verdict without changing it. The limit: the rules know four faults, and one of six generated ranking cases comes out as unclear.
- **A fix is ready only after it passes checks.** The fixed query and index must return enough rows that match the query's filter, hold recall of 0.8 or return the named article, and stay within 100 ms warm and 300 ms cold. The limit: times come from a cost formula, not a stopwatch.
- **No docs example without a pass.** A failed check withholds it. The limit: the example sends only the query. For the ranking and tokenizer faults the fix is in the index, so running the example still hits the old index.

![The obvious fix rejected by the checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vector-search-support-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Synthetic customers]
  A --> D[Probes and cause rules]
  D --> E[Search engine in Python]
  D --> F[Fix and validator]
  A --> N[First read and reply check]
  N -.-> M[Optional model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic, uvicorn |
| Search | Own code: clustered vector search, exact scan and BM25 |
| Page | One static HTML file |
| AI | Optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and bash.

```bash
cd projects/vector-search-support-agent
./run.sh setup
./run.sh test
./run.sh eval    # writes eval-report.md
./run.sh serve   # http://127.0.0.1:8047
```

Set `LLM_GATEWAY_URL` to a gateway with a `/v1/chat/completions` route to get a model's first read and reply. Without it, keyword rules and a code-written reply are used. The app sends no API key and no model name.

## Technical details

- **Privacy:** with a gateway set, pressing the diagnose button sends it the customer message and a visitor address, and for the reply the cause and probe facts, plus the fix and check count when a fault was named. Results are held in memory.
- **Engine:** text is turned into vectors by hashing words into 24 dimensions. No embedding model is used.
- **Latency model:** 8 ms per round trip, plus a cost per cluster searched, row returned and kilobyte sent.
- **Customers:** five are shown, one healthy and four with one planted fault. A test checks that the diagnoser does not use the fault label.
- **Eval:** five customer kinds across six seeds. The misses are listed on the Eval tab. The cases are generated with the code, so the scores say nothing about real customers.
- **Not included:** no real search service, no customer accounts, and nothing is changed in any customer system.
