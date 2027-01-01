# A reference gauge read wrong: which orders does that affect?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bad-gauge-order-trace.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PySpark](https://img.shields.io/badge/PySpark-4.0-E25A1C?logo=apachespark&logoColor=white)](https://spark.apache.org/)
[![Delta Lake](https://img.shields.io/badge/Delta_Lake-00ADD4)](https://delta.io/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A plant finds that its test gauge was reading too low. This app finds the orders whose instruments need
a second test, and which the customer already has.

**Live demo: [bad-gauge-order-trace.demo.tanglement.ai](https://bad-gauge-order-trace.demo.tanglement.ai)**

The plant, instruments, customers, orders and readings are made up.

![The sentence, the three start days and the list of orders](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bad-gauge-order-trace/docs/screenshot.png)

## Try it

1. Press **Find the orders**. You read that 509 instruments in 84 orders need a second test, and that 81 of these orders are already with the customer.
2. Under **Since when do we doubt the gauge?** choose **Since the most likely day**. The sentence drops to 241 instruments in 59 orders, and three lines stand side by side.
3. Click the first order number. Its serial numbers open.
4. Click a serial number. You see the reading, the gauge, the calibration paper and the order line.
5. Press **Copy note for the quality manager**. A plain text note appears. Nothing is sent.

**Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Sentence and list | Orders to retest, delivered ones first; shelf stock apart |
| Since when | Three choices of start day |
| The way | Reading, gauge, calibration paper, order line |
| Two reports | As sent and as they are now |
| Practice cases | What each choice misses and over-tests |

## Why it is built this way

- **It follows the gauge, not the test stand.** Readings join the gauge log by stand and time. The gauge spent eight days on another stand. Joining by stand name would add 40 instruments that need no test and miss 28 that do.
- **A gauge that reads low makes instruments look high.** An instrument at 99.70 psi on a true 100 psi looks perfect against a gauge that also shows 99.70. It is really 0.30 % low, outside a 0.25 % limit. An instrument is cleared on paper only if it stays inside its limit after subtracting 0.30 + 0.02 %. A test checks this against the true values.
- **The day it was found is not the day it began.** Every stand measures one check piece each morning. The app searches for the day this gauge parts from the others, as a jump or a creep. If all move together, the check piece changed and the gauge is not blamed.
- **The old report stays readable.** The doubt is version 1 of the cleaned readings table. A test recomputes the report as sent from version 0.
- **No winner is named.** Counting from the last good calibration misses nothing and tests the most. The searched days test less and miss a few slow creeps.

![One instrument traced from its reading to its order line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bad-gauge-order-trace/docs/detail.png)

## Who runs it this way

- [NIST handbook 2.2.2](https://www.itl.nist.gov/div898/handbook/mpc/section2/mpc22.htm): a lasting change in a check standard can mean the reference or the check standard changed.
- [NIST handbook 2.2.2.1](https://www.itl.nist.gov/div898/handbook/mpc/section2/mpc221.htm): a baseline needs at least 100 check values. This history has 127 mornings.
- [Delta Lake time travel](https://docs.delta.io/latest/delta-batch.html): an older table version can be queried for debugging or auditing.
- [Medallion layers](https://learn.microsoft.com/en-us/azure/databricks/lakehouse/medallion): raw, validated and enriched tables.
- [Unity Catalog lineage](https://docs.databricks.com/aws/en/data-governance/unity-catalog/data-lineage): tracks columns. This app adds which rows depend on one gauge.

## Architecture

```mermaid
flowchart LR
  G[plant.py: made-up raw files] --> S[PySpark job]
  S --> D[(Delta tables: raw, cleaned, ready)]
  D --> P[Parquet exports]
  P --> Q[question.sql in DuckDB]
  P --> N[search.py in numpy]
  Q --> A[FastAPI]
  N --> A
  A --> B[Browser]
```

Spark runs when the image is built. SQL and search run at every press.

## Stack

| Layer | Choice |
|---|---|
| Tables | PySpark 4.0.1 in local mode writes Parquet; the `deltalake` package makes the Delta tables (bronze, silver, gold) |
| Question | One SQL file, DuckDB |
| Start day | numpy |
| API and page | FastAPI, Uvicorn, plain HTML and JavaScript |
| Tests | pytest over the whole chain, ruff |

## Run it

Needs Python 3.11 and Java 17 or 21 (for the Spark job), or Docker alone (`docker build -t gauge . && docker run -p 8080:8080 gauge`).

```bash
cd projects/bad-gauge-order-trace
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m gaugetrace.build data
python -m gaugetrace
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no model call, nothing stored about visitors.
- **Data:** made up from a fixed seed; no personal data.
- **Memory:** about 100 MB in use in a 256 MB container.
- **Assumption:** the gauge was never further off than on the day it was found.
- **Assumption:** a test reading varies by less than the stated uncertainty.
- **Limits:** one gauge, one change. On unseen practice cases the search blamed a good gauge 6 times in 33.
- **Left out:** forecasts, live readings, sign-in and customer mail.
- **Main choice:** DuckDB answers requests; a live Spark session was too large for a small host.
- **At ten times the size:** partition readings and run the question in Spark.
- **Azure target:** storage address and catalog would change. Not run there.
- No compliance with any standard is claimed.
