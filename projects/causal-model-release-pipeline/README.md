# Causal Model Release Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://causal-model-release-pipeline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A model that works once still needs a safe way to replace the one in use. This app trains
three small models on marketing funnel data, lets fixed tests decide whether a new version takes over,
and can check whether the data has changed.

**Live demo: [causal-model-release-pipeline.demo.tanglement.ai](https://causal-model-release-pipeline.demo.tanglement.ai)**

The data is invented by a simulator with a known cause and effect graph.

![A promoted run with its gate checks and the recovered graph](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/causal-model-release-pipeline/docs/main.webp)

## Try it

1. In a new session, on the regime_a row, press **Run pipeline**. It is promoted, and a graph and a forecast appear.
2. On the regime_b row, press **Check drift**. Drift fires, and the estimated effect of spend is shown next to the true one.
3. On the regime_b row, press **Run pipeline**. A new version replaces the old one and the error of the effect estimate shrinks.
4. Run bad_units and then tiny. The first is blocked before training and the second is rejected.
5. On the tiny result, press **Ask the reviewer**. A connected model proposes a verdict. Then try **Roll back** and the **Eval** tab.

## What it does

| Part | What it does |
|---|---|
| Data batches | Runs the pipeline or a drift check on a prepared batch |
| Model registry | Lists trained versions with their status |
| Serving: champion | Shows the graph, an effect estimate and a 7 day forecast |
| Eval | Scores the graph, the gate, drift and the handling of replies |

## How the AI is kept honest

- **The gate decides a release, and the model only comments.** Limit: the gate's thresholds are chosen by hand.
- **A batch that fails the data contract is not trained on.** It checks columns, missing values, ranges and row count. Limit: wrong values inside the ranges pass.
- **A version is promoted only if the gate checks pass.** They cover rows, graph stability and size, forecast and predictor scores, and the current version. Limit: the comparison uses the new batch's own last quarter.
- **A graph edge is kept only if it survives resampling.** It must appear in 60% of 8 resamples. Limit: some arrow directions come from a known order of the funnel, not from data.
- **Drift fires on two changed links or a shifted column.** Once a version serves, a batch that passes the data contract is compared with it. Limit: arrow direction is ignored, and the forecast's coverage does not fire it.

![A tiny batch rejected by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/causal-model-release-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Simulated batches]
  S --> C[Data contract]
  C --> T[Train three models]
  T --> G[Release gate]
  G --> R[(Registry in memory)]
  G -.->|gate report| M[Optional model reviewer]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Models | NumPy: causal graph, trend forecast and latent predictor |
| Page | One HTML file with inline script |
| Model | Optional chat endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Then open port 8080 on your machine.

```bash
cd projects/causal-model-release-pipeline
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn cmrp.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` to use a reviewer.

## Technical details

- **Models:** a graph search with linear effects, a trend filter for signups, and a predictor of the next state built from two principal directions. The predictor is a simple linear stand-in.
- **State:** it is in memory.
- **Privacy:** there is no sign-in. When you ask a connected model for a review, the gate report and the visitor's address are sent to it.
- **Reviewer:** some malformed model replies leave the review waiting with no answer.
- **Effects:** the estimate assumes straight line relations and no hidden causes.
- **Eval:** the data cases come from the same simulator and the replies are written by hand, so scores say nothing about real data.
- **Not included:** a task cluster, a deep learning library, saved models and real data.
