# Scoring attack paths, and stopping bad scores

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://attack-path-model-platform.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team wants to know which routes through its network an attacker is likely to use.
A model can score them, but a bad model or a broken data feed gives confident wrong scores.
This demo shows checks that catch both.

**Live demo: [attack-path-model-platform.demo.tanglement.ai](https://attack-path-model-platform.demo.tanglement.ai)**

The network, its findings and the outcomes are all invented.

![A nightly batch quarantined, with the broken feature marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/attack-path-model-platform/docs/main.webp)

## Try it

1. Press **Domain controller** to see an asset classified from its nearest labelled neighbours. Then press **Not an asset**: it declines to guess.
2. Press **Run the release gates**. Version v3 scores 0.959 offline but 0.737 when replayed with the values known at the time, and is marked blocked.
3. Press **Canary v2**, then **Force a canary of v3**. The first is marked promotable, the second rolled back.
4. Press **Scanner upgrade**: the batch is quarantined. Press **New cloud account**: it reads as a real change, and the scores are published because no feature is out of range or stale.
5. Press **Show the eval** for results by asset class, search recall and the four batches.

## What it does

| Part | What it does |
|---|---|
| Classify an asset | Finds similar labelled assets, then takes a model's answer or a weighted vote, or says unknown |
| Release a model | Compares three model versions and canaries one against v1 |
| Tonight's scoring batch | Checks the features, publishes or quarantines, and may name a likely cause |
| Evaluation | Runs the offline checks without model calls |

## How the AI is kept honest

- **A model is judged on the features it would have had.** Each version is replayed with a point-in-time join and three fixed limits. Limit: the data is synthetic, and the page does not let you train your own.
- **A broken range or stale feed holds the batch.** More than 1% of values out of range, or more than 5% stale, quarantines it. Limit: a fault that stays in range and fresh still publishes.
- **A clearly worse candidate is marked rolled back.** A Brier score more than 0.02 worse than v1 fails it. Limit: this is a comparison on stored outcomes; no live traffic moves.
- **Code checks the language model's answer.** A label needs a cited neighbour with that label. Limit: "unknown" needs no citation, a drift-only night accepts either verdict, and some malformed replies end in a server error.

![The three versions and their release gates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/attack-path-model-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Model versions and release gates]
  A --> N[Nightly feature checks]
  A --> S[Asset search]
  S -->|optional| G[LLM gateway]
  N -->|optional| G
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Model | logistic regression written in plain Python |
| Search | hashed word vectors; an inverted-file index checked in the evaluation |
| Page | static HTML with a script |
| Language model | optional, reached through `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/attack-path-model-platform
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m attack_path_platform.evaluate   # exits non-zero if a check fails
./run.sh
```

Then open port 8080 on your machine. Without `LLM_GATEWAY_URL`, the vote and the rules answer.

## Technical details

- **Data:** invented paths from fixed seeds; 500 are held back for replay. The registry is built in memory.
- **Gates:** replay AUC at least 0.80, offline minus replay at most 0.03, replay Brier at most 0.19.
- **Classify:** if the closest neighbour's similarity, rounded to three decimals, is under 0.2, no model is asked. The vectors are lexical, not learned.
- **Scoring API:** `/api/score` refuses unknown features, out-of-range values and a missing feature that the chosen version uses.
- **Privacy:** when a model is asked, the first `x-forwarded-for` address goes to the gateway. Classify also sends your typed text; the batch triage sends feature statistics and the change log.
- **Not included:** user accounts, stored results, distributed training, real publishing of scores.
