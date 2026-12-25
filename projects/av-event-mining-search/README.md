# Find rare driving events by describing them in plain words

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://av-event-mining-search.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

Teams that build self-driving software need examples of unusual moments hidden in their drive
logs. Here you type what happened, compare three ways of searching, and turn the hits into a
dataset record that says how it was made.

**Live demo: [av-event-mining-search.demo.tanglement.ai](https://av-event-mining-search.demo.tanglement.ai)**

The 1,500 clips are invented text descriptions, not video. No model is called.

![Three rankers side by side for one query](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/av-event-mining-search/docs/main.webp)

## Try it

1. Press **cyclist cut-in after dark**. Three lists are shown: bm25, vector and hybrid.
2. Press **wildlife in mist**. The bm25 rows shown all say wildlife, while the vector list also finds deer and stray dog clips.
3. Set **weather** to snow and press **Find events**. The lists now hold clips labelled as snow.
4. Press **Curate these hits into a dataset**. The hybrid search runs again, and you get an id, the index version, part of a hash and a count of each condition.
5. Press **Show the eval**. Mean recall at 20 is 0.332 for bm25, 0.887 for vector and 0.773 for hybrid, and three checks pass.

## What it does

| Part | What it does |
|---|---|
| Search | Ranks clips by shared words, by a concept vector, and by a blend of the two |
| Weather filter | Keeps clips with the chosen weather label |
| Dataset | Returns search settings, index version and a count per condition |
| Eval | Scores the three rankers on 15 labelled queries |

## Why it is built this way

- **Rankers are measured, not assumed.** Vector search scores above hybrid on this set, and the page says so. Limit: the vector is a hand-written word map built from the phrase lists that also write the clips.
- **A dataset id follows from its record.** It is the start of a SHA-256 hash of the query, ranker, weather filter, requested number of hits, index version and sorted clip ids. Limit: clip order and condition labels are not hashed.
- **Some bad settings are refused.** The search and dataset requests reject an unlisted ranker name, and an unlisted weather name that is not empty. Limit: an empty one means no filter, and the compare request ignores the ranker name.
- **The eval has pass marks.** Hybrid must beat bm25 by at least 0.2 and reach 0.7, and each query needs at least 3 relevant clips. Limit: no check compares hybrid with vector.

![The dataset record and the eval table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/av-event-mining-search/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  G[Seeded clip generator] --> I[In-memory index]
  A --> I
  I --> W[Word ranker]
  I --> V[Concept vectors]
  W --> H[Rank fusion]
  V --> H
  A --> E[Eval]
  A --> D[Dataset record]
```

The clips are generated from a fixed seed when the app starts, so the same code builds the same library.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Search | BM25 and hashed concept vectors, with NumPy |
| Page | one static HTML file with an inline script |
| Container | Dockerfile |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/av-event-mining-search
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn avmine.api:app --port 8000
```

## Technical details

- **Word ranker:** BM25 with k1 1.5 and b 0.75 over the clip text, after a short list of common words is dropped.
- **Vectors:** common words are dropped, listed words are mapped to concepts or removed, and the result is hashed with a sign into 256 dimensions and compared by cosine.
- **Fusion:** reciprocal ranks with k 60, taken from the top 100 of each ranker, with the vector side weighted 2. The weather filter is applied afterwards.
- **Recall:** the relevant clips found, divided by 20 or by the number of relevant clips, whichever is smaller.
- **API:** the pages under `/docs` list the JSON endpoints.
- **Not included:** no video, no trained embedding model, no vector database and no stored datasets. The record is returned and not saved.
