# Holdings feed incremental lab

A small, real data pipeline for daily investment holdings feeds. Position files from custodians land in a raw layer, pass data-quality gates, merge incrementally into a curated layer, and publish only the changed rows for downstream teams such as actuarial and analytics. The data is synthetic.

## What to try (about three minutes)

1. Load batch 1, then batch 2. Rows that fail a gate go to quarantine with the rule that stopped them (missing price, negative quantity, unknown security, price far from reference). A repeated row in the feed collapses to one.
2. Load batch 3, then replay batch 2. A replay inserts and updates nothing and adds no downstream rows.
3. Click any row to see its lineage from raw to curated to downstream.
4. Run the pipeline review. It runs the same three batches twice, once as a full refresh and once incrementally, checks the curated results are identical, and reports how many rows each approach scanned, with the future-state recommendations that follow.

## Why it is built this way

- Incremental by key, not by rebuild: the curated table is merged on portfolio and security, so a late or repeated file cannot double count.
- Bad rows are quarantined with a named rule, so the feed owner fixes the source and the pipeline never silently drops data.
- Downstream consumers receive deltas, not the whole book, which keeps their jobs small.
- The review compares full refresh with incremental load on identical input, so the recommendation rests on a measured result.

## Technical details

- Python 3.11, FastAPI, DuckDB (in-memory, SQL for every transformation, `INSERT ... ON CONFLICT` merge, `md5` row hashes for change detection).
- Layers: `bronze` (raw, tagged with batch and load time), `silver` (curated, one row per portfolio and security), `gold_changes` (inserted or updated rows per batch), plus `quarantine` and a `runs` log.
- `src/lab/feeds.py` holds the deterministic batches; `src/lab/pipeline.py` the load, gates, merge, lineage and review.
- Run locally: `pip install -e .[dev]`, `pytest -q`, `uvicorn lab.api:app`. The state lives in memory and resets on restart.
