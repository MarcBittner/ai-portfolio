# research-index-cost-planner

![plan comparison](docs/screenshot.png)

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A small research-literature service: papers and patents are stored once in a relational table and once in a search index, and every query is answered by whichever storage path is cheapest and still correct. The page shows, for each query, which path ran, how long it took, how many rows or index entries it touched, and what that would cost per million queries. It also shows what happens around the data: bad records are quarantined at ingestion with a reason, and when the search index goes down the service keeps answering from the relational store, says so, and raises an alert with a runbook line.

**Live:** https://research-index-cost-planner-demo.tanglement.ai. All data is synthetic: 6,000 generated records across aerospace, genomics, oncology, autonomous systems and battery materials. No language model is involved; ranking, planning and alerts are plain code.

## Try it in three minutes

1. Press **1**. A search for "lithium dendrite" limited to patents from 2025 is planned. The card says why the planner chose filter-then-rank, and how many index entries it read.
2. Press **2**. The same query runs three ways. Relational scans 417 rows and orders by citations. Search-then-filter ranks first and filters after, so it keeps 1 of the 8 right answers. Hybrid filters in the relational store, ranks only those rows, and is exact at the lowest cost.
3. Press **3**. A batch of six records arrives; three are bad (impossible year, unknown kind, empty id). They go to quarantine with the reason, the other three load. Press it again: the good ones become updates, not duplicates.
4. Press **4**. The search index goes down. The same query still answers, labelled as degraded, and the Operations card shows a critical alert, the degraded-answer count and a runbook line for each alert.
5. Press **5** to bring the index back.

The outage switch and the counters are shared by every visitor of the demo.

## Why it is built this way

- One question per query: where is the work? Filtering by kind, year or organisation is a cheap indexed read in the relational store; ranking by relevance is cheap in the inverted index. Doing the filter first and ranking only the survivors is exact; ranking first and filtering after loses answers when the filter is tight. The planner's choice and its reason are always visible, and Compare shows the alternatives with measured recall.
- Cost is modeled, not billed: one unit per row examined, a tenth per index entry read, one per document fetched, at an assumed $0.40 per million units. The point is the ratio between strategies, and the constants are in `store.py`.
- Failure is part of the product. Validation, quarantine, idempotent upserts, structured error bodies with a request id, latency percentiles against a budget and degraded answers are all tested, because those are the parts that page someone at night.
- The synthetic corpus keeps the demo honest about being a demo and fits in a 128 MB container.

## Run it

```
pip install -e .[dev]
ruff check src tests && pytest -q
PYTHONPATH=src uvicorn rdplan.api:app --port 8080
```

## Technical details

- FastAPI, SQLite (in memory) with indexes on (kind, year) and organisation as the relational store, and a hand-written BM25 inverted index (k1 1.5, b 0.75) as the search store. A global lock guards both; documents are indexed on ingest and unindexed on update.
- `store.py`: validation, upsert plus re-index, quarantine table, the three strategies. Hybrid reads `min(filtered ids, postings)` per term. Search-then-filter over-fetches three times the limit before filtering.
- `planner.py`: strategy choice, timing, the outage fallback and the comparison against the exact (hybrid) ranking.
- `metrics.py`: ring buffer of 500 latencies per route, p50 and p95, error counts, alert rules with runbook text.
- API: `POST /api/search`, `POST /api/compare`, `GET /api/sample-batch`, `POST /api/ingest`, `GET /api/quarantine`, `POST /api/faults`, `GET /api/metrics`, `GET /api/stats`, `GET /health`.
- Tests (`tests/`) cover validation, quarantine, idempotent re-index, exactness of hybrid against post-filter search, postings read, relational row cost, planner choice, outage degradation, alert rules, structured 500s and 422s.
- Limits: the corpus is synthetic and in memory, a restart reloads it; relational matching is whole-word, not stemmed; the cost constants are an assumption.
