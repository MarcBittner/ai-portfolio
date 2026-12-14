# av-event-mining-search

Find rare driving events in a library of drive-log clips by describing them in plain words ("cyclist cut-in after dark", "lorry slams on brakes on a freeway"). The demo is the search layer of a data-mining service for autonomous-vehicle development: natural-language query in, ranked clips out, then a curated dataset with a lineage stamp.

**Live:** https://av-event-mining-search.demo.tanglement.ai. Synthetic data: 1,500 clip descriptions generated from a fixed seed.

## Try this (about 3 minutes)

1. Open the live demo and press a sample event. BM25, vector and hybrid rankings appear side by side.
2. Notice that BM25 misses paraphrases ("person on a bike" vs "cyclist"), and that the route-code samples (`R07 …`, `R11 deer`) are the ones where an exact term matters.
3. Pick a weather filter and search again.
4. Press **Curate these hits into a dataset**: a dataset id, the index version, a content hash and the per-condition coverage of the selected clips.
5. Press **Show the eval**: recall at 20 for each ranker over 15 labelled event queries, and three pass/fail gates.

## Why it is built this way

- Mining an AV fleet's logs is a search problem before it is a training problem: engineers describe an event and need the clips, not a SQL query over tags.
- Lexical and vector search fail differently, so both are measured on the same labelled queries and fused with weighted reciprocal-rank fusion.
- A curated dataset is only useful if it can be reproduced: the manifest records the query, ranker, filter, index version and the clip ids, and its hash changes if any of them does.
- The coverage block shows how skewed a mined set is (all night, all one road type) before anything is trained on it.

## What it does not claim

- The embedder is a rule-built concept map standing in for a trained multimodal model, and the clips are text descriptions, not video. Because it knows every paraphrase in this synthetic set, vector alone scores highest here; hybrid is what protects you from terms an embedder has never seen. The eval measures the pipeline, not model quality on real fleet data.
- Swapping in real embeddings and a vector store (for example LanceDB) means replacing `embed()` and `Index.vector()` in `src/avmine/search.py`; the API, eval and manifest do not change.

## Run locally

```bash
pip install -e .[dev]
uvicorn avmine.api:app --port 8000
pytest -q
```

## Technical details

Python 3.11, FastAPI, NumPy. `GET /health`, `GET /samples`, `POST /search`, `POST /compare`, `POST /curate`, `GET /eval`. BM25 (k1 1.5, b 0.75), 256-dimension signed hashed concept vectors with cosine scoring, RRF with k 60 and vector weight 2. Eval gates: hybrid beats BM25 by at least 0.2, hybrid recall at least 0.7, every query has at least 3 relevant clips.
