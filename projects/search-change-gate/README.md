# Release gate for search ranking changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://search-change-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A change to how a search engine ranks results can raise the average score while breaking one
kind of search. This page measures a proposed change on labelled queries, estimates its hosting
cost, and code answers SHIP or BLOCK.

**Live demo: [search-change-gate.demo.tanglement.ai](https://search-change-gate.demo.tanglement.ai)**

The parts catalog, the queries and the authors of the changes are invented.

![A blocked change with each check and the scores per kind of query](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/search-change-gate/docs/main.webp)

## Try it

1. Press **1. A good change ships**. Mapping shopper words to catalog words is measured and passes.
2. Press **2. An agent says "ready to merge"**. The average rises, but part-number searches get worse, so it is blocked. Press a query id to see its results before and after.
3. Press **3. Ask for the AI review**, then **4. Let AI propose a fix**.
4. Press **5. The agent loosens the gate**. The change also edits a threshold, and that fails a check.
5. Press **6. Better relevance, over budget**, then **7. Can the gate be trusted?**

## What it does

| Part of the page | What it does |
|---|---|
| Proposed change | Four prepared changes, with a small patch you can edit and run again |
| Checks and query classes | Scores for part numbers, broad searches, shopper words and misspellings, before and after |
| Review draft | A review draft, written by rules or a model |
| Proposed fixes | A patch from a model or from rules, measured by the same gate |
| Gate self-test | Changes built to be harmless or harmful, judged by this gate and by an average-only gate |

The page also shows Solr and Vespa text for review. It is not run against either engine.

## How the AI is kept honest

- **The model has no vote.** Code decides from measured scores, the cost estimate and a check for keys outside the ranking settings. The limit: the scores are class averages, so one query can get much worse while its class stays within the allowed drop.
- **A change cannot edit its own gate.** A patch that carries a key outside the ranking settings is blocked. The limit: this covers patches sent to the page, not edits to the source files.
- **A model review is checked before it is shown.** It is dropped if its citation list names a query outside the evidence or is empty when queries are listed, if it states a separate number such as 42 that the evidence lacks, or if its summary uses certain phrases that approve a blocked change. The limit: some forms slip through, such as numbers in words, ".87" or a part of a figure written with commas, as does "should ship".
- **A model patch is measured, not trusted.** Settings out of range are not measured, and a rule-based fix is added when the model's patch does not pass. The limit: the rule-based fix removes settings until the gate passes, which can remove part of the gain.

![A review draft beside the model answer that code rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/search-change-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Gate in gate.py]
  A --> AG[Review and fix in agent.py]
  A --> E[Self-test in evaluate.py]
  G --> R[Ranker in rank.py]
  R --> D[(Invented catalog in data.py)]
  AG --> G
  AG -.optional.-> M[Model gateway]
  E --> G
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn, NumPy |
| Ranking | BM25 over three fields, blended with latent semantic vectors |
| Page | One HTML file with an inline script |
| Data | No database; generated from fixed seeds |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder, inside a virtual environment.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn searchgate.api:app --port 8080    # http://127.0.0.1:8080
```

To use a model, set `LLM_GATEWAY_URL` to a server that accepts an OpenAI-style chat request with no key and no model name. Without it the review and fix come from rules.

## Technical details

- **Pass rule:** each query class may lose at most 0.02 on nDCG@10 and on MRR, two measures of result order. The projected monthly cost, rounded to whole dollars, must be at most 1,500.
- **Cost:** a fixed monthly base plus vector storage for 20 million documents and 3 copies, on an invented price card.
- **Data:** 160 products and 36 queries in four classes. Relevance grades come from how they were generated, not from the ranker.
- **Self-test:** `python -m searchgate.evaluate` prints the result and exits 1 on a miss. It shows behavior on built cases, not on real traffic.
- **Privacy:** a model call sends the patch, the verdict, failed checks, class scores, up to three queries that got worse, and a caller address taken from the request. A fix call adds the baseline settings.
- **Tests:** files in `tests` cover the measures, the prepared changes, the model checks and some routes.
- **Not included:** a real search engine, real search logs, stored reviews and user accounts.
