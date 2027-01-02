# Which search would meaning spoil?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://meaning-search-release-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A grocery shop wants search to understand meaning, not only typed words. The average can rise
while single searches get worse. This page judges every search and shows why the worst one went wrong.

**Live demo: [meaning-search-release-check-demo.tanglement.dev](https://meaning-search-release-check-demo.tanglement.dev)**

All data is invented.

![The stop verdict and the three result lists for the worst search](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/meaning-search-release-check/docs/screenshot.png)

## Try it

1. Press **Check the new ranking**. You read **Stop**: 5 of 60 searches get worse, although the average rises.
2. Read **The search that got worst**, "non bio washing liquid". Washing up liquid now stands above laundry detergent. Open **The gap, part by part**.
3. Move **How much meaning counts** to 0%. The line changes to **Release**, because this is today's ranking.
4. Type your own words in **Type another search** and press **Show the three lists**. Words outside the 60 searches get no score.

No step from 10% to 100% is safe to release.

## What it does

| Part | What it does |
|---|---|
| Verdict line | Release, label first or stop, with the average of the first five places |
| Slider | Weight of meaning in the new ranking, 0 to 100% in steps of 10 |
| Three lists | Keywords, meaning, and both, five products each, with labels in words |
| The reason | Splits the gap between two products into parts that add up to it |
| How this was decided | Rule, limits, and 40 made-up changes |

## Why it is built this way

- **Every search is judged.** A fall of more than 0.10 in one search's score (nDCG, first five places) stops the release, even when the average rises.
- **Unlabelled is not wrong.** Every label an unlabelled product could have is tried. The answer is worse, fine, or label these first. Over six unlabelled is always open.
- **The reason is exact.** A search's meaning vector is the sum of its word vectors, so the gap splits by list and word. A test adds the parts back for all 60 searches.
- **The labels are imperfect.** Only the first ten of an older version's two lists were labelled. With a fixed seed, about one label in twenty is off by a step: 37 of 757.

Accepting a worse search anyway is a person's decision.

On 30 changes the check stopped 14 of 14 bad ones and stopped 1 of 16 good ones for nothing. It asked for labels 9 times. "Release if the average does not fall" stopped 4 of 14 bad ones. On 10 changes kept aside, the check stopped 6 of 6 bad ones and 2 of 4 good ones; the average rule stopped 1 of 6 bad ones.

![The reason split into parts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/meaning-search-release-check/docs/detail.png)

## Who runs it this way

The design follows these documents. They could not be opened while building, so check them.

| Source | Used for |
|---|---|
| [OpenSearch normalization processor](https://docs.opensearch.org/latest/search-plugins/search-pipelines/normalization-processor/) | min_max and weighted mean of two lists |
| [OpenSearch rank eval](https://docs.opensearch.org/latest/api-reference/search-apis/rank-eval/), [Elasticsearch rank eval](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval) | A score per search, and unrated results |
| [Semantic search in a large shop](https://arxiv.org/abs/1907.00937) | Meaning added beside keywords, learned from purchases |
| [Shopping queries dataset](https://arxiv.org/abs/2206.06588) | Four labels, gains 1.0, 0.1, 0.01, 0 |
| [Lucene BM25Similarity](https://lucene.apache.org/core/10_3_1/core/org/apache/lucene/search/similarities/BM25Similarity.html) | Keyword formula, k1 1.2, b 0.75 |
| [scikit-learn TruncatedSVD](https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.TruncatedSVD.html) | Latent semantic analysis |

## Architecture

```mermaid
flowchart LR
  T[tools: scikit-learn training] --> V[(vectors.json, labels.json)]
  B[Browser page] --> A[FastAPI api.py]
  A --> C[check.py and judge.py]
  A --> X[explain.py]
  C --> E[engine.py: keywords, meaning, both]
  X --> E
  E --> V
```

## Stack

| Layer | Choice |
|---|---|
| Server and page | Python 3.11, FastAPI, Uvicorn, one HTML file |
| Keyword search | BM25 in Python |
| Meaning | scikit-learn TF-IDF and TruncatedSVD, trained ahead, saved as JSON |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/meaning-search-release-check
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m meaningcheck    # http://127.0.0.1:8080
```

To train again: install `.[train]`, run `tools/train.py`, then `tools/make_labels.py`.

## Technical details

- **Privacy:** no sign-in, no cookies, typed searches are not stored or logged.
- **Limits:** 60 searches and 445 products are small. Latent semantic analysis is a small stand-in for a larger trained model. The exact split would not hold for a transformer.
- **Keyword fidelity:** document lengths are exact here. The scores were not compared with a running Lucene.
- **OpenSearch:** the folder `opensearch/` holds a mapping, query and pipeline with the same numbers. They were not run on a cluster.
- **Data:** `tools/make_data.py` writes the shop. No tested search is in the training log.
- **Tests:** rule, gap split, typed searches, and that the check never reads the needs.
- **Assumption:** if any possible labelling lowers the average, it counts as falling.
- **Left out:** misspellings, filters, A/B test: separate jobs.
- **Main choice:** judge each search. Not taken: one average, which let bad changes through above.
- **Ten times the size:** cache each ranking and use a nearest neighbour index. The split stays.
- **People's data:** none here. Real search logs are personal data and need a lawful basis and a deletion rule before training.
