# May research use this morning's lab file?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lab-results-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Dagster](https://img.shields.io/badge/Dagster-1.13-4F43DD)](https://dagster.io/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A lab file can look right, label included, while every value is a thousand times off. Or the jump is real and is the best news of the year. For the person who heads data products, this app says which it is, and which tables, services and dates wait for the answer.

**Live demo: [lab-results-release-gate.demo.tanglement.ai](https://lab-results-release-gate.demo.tanglement.ai)**

The firm, laboratory, compounds, people and figures are all made up.

![The answer for one delivery, with the proof for each stopped test](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-results-release-gate/docs/screenshot.png)

## Try it

1. Press **Check this delivery**. The page reads "Two of six tests stopped: the values are in micromolar and the label still says nanomolar."
2. Read **The proof**. Each stopped test shows the control compound's last 20 runs, with today's dot far from them, and a question for the laboratory. Under **What waits** are five data products, and "3 others are fresh".
3. Under **How much to hold when a check fails**, choose **Hold the whole delivery**. Eight products wait. Choose **Hold nothing, pass it on with a warning** and none do. The counts over 60 past deliveries change with each choice.
4. Press **Copy these five lines** for the project teams.

**Delivery to check** offers four more files. **Start over** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Delivery check | Use it, stop it, or a person must look, for each of six tests |
| Proof | The control compound's runs, four checks, a drafted question |
| What waits | Owner, people, data age, checks passed, next roadmap date |
| Holding choice | Three ways to hold, each with its cost over 60 past deliveries |

## Why it is built this way

- **The control compound decides.** It is a known compound measured in every run. If it and compounds measured before jump about a thousandfold, the unit is wrong. If they hold and only new compounds move, that is chemistry.
- **Each test sets its own limit.** The allowed movement comes from that test's earlier runs. The two multipliers were chosen on the first 30 past deliveries only.
- **Missing proof is never "use it".** A missing control, an unknown unit spelling or an unexplained move goes to a person.
- **The file is never repaired.** A wrong label gets a question, not a correction.
- **Dagster decides what waits.** Failed checks are blocking, so whatever was not built waits. A test compares that with a list written by hand.

On the 30 deliveries not used to set the limits, 1 of 180 decisions let a wrong test through, none stopped a good one and 4 went to a person. Over all 60 the numbers are 2, 0 and 9 of 360. Both misses are one kind: only the rows of never-measured compounds changed unit, which looks like a discovery.

The three choices cost different things. Holding only failed tests let 60 wrong results through, held back 120 good ones and cost 174 product-days. Holding everything: 60, 3,300 and 352. A warning only: 720, 0 and 0. In these deliveries the wider hold caught nothing more, and the page says so.

![The products that wait, and the cost of each holding choice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-results-release-gate/docs/detail.png)

## Who runs it this way

| Source | What is taken from it | How it was checked |
|---|---|---|
| [Dagster asset checks](https://docs.dagster.io/guides/test/asset-checks) | A blocking check that fails stops what is below it | Page read 1 January 2027 |
| [dbt severity](https://docs.getdbt.com/reference/resource-configs/severity) | The same choice between error and warning | Page read 1 January 2027 |
| [Comparability of mixed IC50 data](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0061007) | Unit errors were the most common error in public results studied | Article read 1 January 2027 |
| [Minimum Significant Ratio](https://europepmc.org/article/MED/24260775) | Reference compounds show how well a test repeats | Abstract read 1 January 2027, not the chapter. Our limits are not that ratio |
| [Open Data Contract Standard](https://bitol-io.github.io/open-data-contract-standard/latest/) | One file per test | Files pass the published 3.1 schema in a test |
| [Open Data Product Standard](https://bitol-io.github.io/open-data-product-standard/latest/) | One file per product | Files pass the published 1.0.0 schema in a test |
| [UCUM](https://ucum.org/ucum) | Unit codes | Through the `ucumvert` library |

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  F[Product and contract files] --> P[Dagster graph]
  A --> P
  G[generator.py] --> P
  P --> R[rules.py]
  P --> D[(DuckDB)]
  G --> C[count.py] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with plain JavaScript and SVG |
| API | Python 3.11, FastAPI, Uvicorn |
| Pipeline | Dagster, run in the process at each press |
| Data | DuckDB in memory |
| Units | `ucumvert` and `pint` |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/lab-results-release-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m labgate
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in and no upload. A press sends two fixed choices, and nothing is stored.
- **Limits:** five prepared files; you cannot bring your own. The generator is ours, so the counts show how the rules behave on our cases, not on real laboratory data.
- **Data:** made by a seeded generator that records what it did to each test before the checks see it.
- **Tests:** rules, failure cases, recovery after a corrected resend, the count.
- **Assumptions:** the laboratory answers in 2 working days, and today is 2 March 2027.
- **Left out:** a catalogue, sending, repairing, advice on compounds.
- **Main choice:** a real Dagster run at each press. Not taken: a drawn diagram with fixed results.
- **At ten times the size:** run Dagster as a scheduled service and keep tables in a warehouse.
- **People's data:** none is held, and no patient data exists here. Product owners are team names.
