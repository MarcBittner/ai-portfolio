# retail-mart-dataops-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://retail-mart-dataops-desk-demo.tanglement.dev

![data quality tests failing and bad planogram rows held in quarantine](docs/screenshot.png)

Shelf scans, product catalogs and client planograms have to become numbers that retail clients can rely on. This desk runs the whole daily load and shows what happens when a feed is bad, access is too wide or a query costs too much. Every company, store and product is invented.

## Try it
1. Press **Planogram feed drift**, then **2. Run the guided pipeline**. Three tests fail, the bad rows are held with reasons, and the rerun is clean.
2. Press **Access policy regression** and run it. Three findings are fixed: unmasked personal data, a raw table open to client readers and a missing client row filter.
3. Press **Runaway dashboard query** and run it. A 900 MB unfiltered export is blocked, with a filtered rewrite that scans 210 MB.
4. In **Ask a governed metric question**, type `How many ops issues are still open?` and press **Ask**. You see the metric definition, the SQL run by code and its lineage.
5. Press **Run eval** to check all four sample runs.

## Why it is built this way
- A model may only pick a metric from a fixed catalog. Code runs the stored SQL, so a question cannot inject a query.
- Bad inbound rows are quarantined with a reason and never dropped silently.
- Each client extract names its source batches, checksums and model versions.
- Scan size is estimated before a query runs, so the cost limit can stop it.

## Technical details
- Python 3.11, FastAPI, one static page, an embedded SQLite warehouse built fresh for each run.
- 11 dbt-style models and 13 data tests written as SQL; five governed metrics; four roles with masking and row filters.
- Sources, storage sizes and prices are synthetic stand-ins. No cloud account is used.
- `LLM_GATEWAY_URL` enables a model for question routing; without it, written rules match the question.
- Tests (pytest) cover the four runs, quarantine, access fixes, the cost limit, extract tracing and rejection of unknown metrics.
- Not included: a real warehouse, scheduling, sign-in.

```sh
cd projects/retail-mart-dataops-desk && docker build -t retail-mart-dataops-desk . && docker run -p 8080:8080 retail-mart-dataops-desk
```
