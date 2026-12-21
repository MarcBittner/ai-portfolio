# carrier-feed-data-platform

A health-benefits data team gets eligibility and claims files from many carriers, each with its own columns, delimiter and date format. If every carrier needs its own code, every launch and every provider switch becomes an engineering project. This demo turns a carrier into configuration. Pick a file, run it, and see it checked against a data contract, loaded, transformed by tested SQL models, and watched by alert rules. The infrastructure for each feed is generated from the same configuration.

**Live:** https://carrier-feed-data-platform-demo.tanglement.dev · all people, claims and files are made up.

## Try this (about four minutes)

1. Run `northwind_elig_20261215.txt` and `bluepeak_members_20261215.csv`: two carriers, different delimiters and date formats, one canonical table.
2. Run `summit_claims_20261215.csv`: loaded, but a model test fails because three claims name members on no roster. The mart shows them as `no_member`.
3. Run the `20261216` files: a renamed column stops one load, a file with bad rows is held back. Each gets a plain-language failure summary.
4. Run `northwind_elig_20261217.txt`: a truncated transfer passes the contract, and the volume alert (against a smoothed history) fires.
5. Classify `partner_drop_8841.dat`: a file with no configuration is identified as claims, with the evidence and a confidence that decides whether a person reviews it.
6. Open a feed under "Feed as configuration": the Step Functions definition (Batch jobs, retries, a failure-summary branch) and Terraform are rendered from the config.

## Why it is built this way

- Per-carrier knowledge lives in one config entry. Adding a carrier is a data change that can be reviewed.
- The contract runs before anything is loaded; a failed header or too many bad rows holds the whole file, and bad rows are kept with a reason.
- Models are plain SQL files with `ref()` dependencies, built in order, with unique, not-null and relationship tests, in the style of dbt.
- Alert rules are data next to the feeds, so a new feed gets the same checks without a dashboard to build by hand.
- The assistant has two jobs, classifying an unknown file and summarising a failed run. Both sit behind one small class so a hosted model can replace the stand-in.

## Run it locally

```bash
cd projects/carrier-feed-data-platform
pip install -e ".[dev]"
PYTHONPATH=src uvicorn cfp.api:app --port 8080
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite for the warehouse, one static page; in memory, 128 MB container, `GET /health`, `$PORT`.
- **Transforms:** SQL files in `src/cfp/models/` with `{{ ref() }}`, built as views in dependency order. This is a small dbt-style runner, not dbt itself; the SQL is portable to a real warehouse.
- **Infrastructure:** `iac.py` renders an AWS Step Functions definition (Batch jobs) and Terraform per feed. It is generated text, nothing is applied and there is no AWS account behind the demo.
- **Assistant:** `llm.py` is a deterministic stand-in (keyword evidence on the header, templated summaries). The two methods are the seam for a model call such as Claude on Bedrock; no model is called here.
- **Observability:** rules in `observe.py`: volume against an EWMA of earlier loads, bad-row rate, model tests, run time.
- **Data:** deterministic, generated from fixed seeds in `data.py`.
