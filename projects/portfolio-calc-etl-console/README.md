# portfolio-calc-etl-console

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A month-end portfolio rebalance run as a configured ETL pipeline, with a web console over the results. The pipeline reads three feeds (securities, prices, holdings), rejects bad rows with a named reason, loads the clean rows into a staging table, and then a calculation engine produces tilted target weights under a position cap, the trades needed to get there, turnover and tracking error against a cap-weighted benchmark. A list of checks then proves the numbers add up. Every threshold and every check is read from one file, `pipeline.yaml`.

**Live:** https://portfolio-calc-etl-console-demo.tanglement.dev. All data is generated and invented.

## Try it in three minutes

1. Press **1. Run a clean month-end feed**. The four pipeline stages appear with row counts, all five checks pass, and the console shows turnover, tracking error, active weight by sector and the largest trades.
2. Press **2. Run a feed with vendor errors**. The feed has a price off by 100x, two stale prices, a negative price, a duplicate security and a price with no security. The transform stage rejects each with its rule, the reject rate passes 8%, and the run **halts before loading**. No trades are produced from bad data.
3. Press **3. Same bad feed, halt threshold 15%**. The run goes through with six rows rejected and listed, and the check "loaded + rejected = rows in" proves nothing was lost.
4. Press **4. Tighter 3% position cap**, or type a cap, tilt or halt value into the boxes. The engine re-runs; an impossible cap (1%, which cannot reach 100% across 60 securities) is refused by the config validator with a message.

## Why it is built this way

- Behaviour lives in configuration. Stages, thresholds and the list of checks are in `pipeline.yaml`; the code has no numbers a reviewer would want to change. The validator rejects a config that cannot work before any data is read.
- Bad data stops the run. A feed with too many rejects halts at transform, which is cheaper than finding it in a trade list.
- The engine is checked, not trusted. Target weights sum to one, no weight is above the cap, buys and sells net to zero within rounding, current holdings reconcile, and every price row is either loaded or rejected.
- Delivery is also configuration: the Dockerfile, the CI job (ruff, then pytest, selected per project) and the health endpoint are the whole release path.

## Run it

```bash
cd projects/portfolio-calc-etl-console
pip install -e ".[dev]"
ruff check . && pytest -q
PYTHONPATH=src uvicorn etlcalc.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, pydantic, PyYAML; plain JavaScript front end in one HTML file; staging table in in-memory SQLite.
- `feeds.py` generates seeded, deterministic feeds (`corrupt=True` adds the vendor errors). `engine.py` holds `transform` (row rules), `target_weights` (cap-weight times a value and profitability tilt, with iterative capping), `calculate` (drift, trades, turnover), `tracking_error` (sector volatilities, 0.55 within-sector and 0.25 across-sector correlation) and `run_checks`.
- `GET /health`, `GET /api/config`, `POST /api/run` with a scenario and optional overrides.
- The factor model is deliberately simple and is not investment advice.
- Tests in `tests/` cover the engine, the config validator and the API. The container listens on `$PORT`, runs as a non-root user and needs about 100 MB.
