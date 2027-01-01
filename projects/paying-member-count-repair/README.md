# Three member counts, and where to repair them

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://paying-member-count-repair.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)

Three tools give three counts of paying members, and whoever heads data must explain why. This
app walks from one count to another, person by person, and shows what each repair changes.

**Live demo: [paying-member-count-repair.demo.tanglement.ai](https://paying-member-count-repair.demo.tanglement.ai)**

The legal help service, its members, its test and all figures are made up.

![Three tools with three counts of paying members](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paying-member-count-repair/docs/screenshot.png)

## Try it

1. See **Product analytics** 1,791, **Marketing** 1,063, **Finance** 748. Press **Show me why they differ**.
2. In the table, press **Show 3 people** under **card refused, counted anyway**. Each made-up person pressed the button, their card was refused, and they were counted.
3. Under **Where do we fix it?**, choose **In the chart: count each person once**. Analytics drops to 1,232, and the test still says the new checkout wins by 28 percent.
4. Choose **At the source**. All three read 748, and the test reads: no difference found, do not ship for this reason.
5. Press **Reset sample data** to return to the first screen.

## What it does

| Part | What it does |
|---|---|
| Three figures | Each tool's count and its rule |
| Walk | Each step is people with one cause, and opens to three of them |
| Checkout test | The result, and the split check |
| Where do we fix it? | Chart, warehouse or source, with each cost |
| 400 made-up tests | Wrong "ship" calls and missed gains, by repair |
| Case topics | Three planted leaks, held back from analysts |

## Why it is built this way

- **Counting each person once is shown not to be enough.** The new checkout sends "Membership Started" on the button press and again on the thank-you page, each with a new insert_id. A refused card still sends the first one.
- **The usual split check passes, and the page shows it.** Visitors are split fairly, so a chi-squared check (`scipy.stats.chisquare`) cannot see a wrong message.
- **Every person in the gap has exactly one cause.** The dbt model `fct_gap_walk` takes the causes in a fixed order. A test checks 50 random months.
- **The page runs what dbt compiled.** The compiled SQL is committed in `dbt/compiled`, and a test fails if it differs from a fresh compile. The analytics and marketing counts come from a stand-in that ignores a repeated insert_id on one device for 7 days.
- **The test rule is set in code before any result.** Two sided at 5 percent, 3,841 visitors for each version for 80 percent power, people counted after 14 days.

![The walk from the highest figure to the lowest](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paying-member-count-repair/docs/detail.png)

## Who runs it this way

Design sources, opened 2027-01-01.

- Doubles and insert_id: <https://amplitude.com/docs/apis/analytics/http-v2>
- A written event plan: <https://amplitude.com/docs/data/data-planning-playbook>
- Tests, unit tests, contracts and metrics in dbt: <https://docs.getdbt.com/docs/build/data-tests>, <https://docs.getdbt.com/docs/build/unit-tests>, <https://docs.getdbt.com/docs/mesh/govern/model-contracts>, <https://docs.getdbt.com/docs/build/metrics-overview>
- The split check (Amplitude runs a sequential chi-squared test at alpha 0.01; this demo runs the plain one): <https://amplitude.com/docs/feature-experiment/troubleshooting/sample-ratio-mismatch>
- Faulty logging as a cause of bad tests: <https://exp-platform.com/Documents/2019_KDDFabijanGupchupFuptaOmhoverVermeerDmitriev.pdf>
- Policy tags on a column: <https://docs.cloud.google.com/bigquery/docs/column-level-security-intro>

## Architecture

```mermaid
flowchart LR
  G[Made-up month from a seed] --> S[Stand-in analytics tool]
  S --> D[(DuckDB in memory)]
  G -->|bills| D
  Q[SQL compiled by dbt] --> D
  D --> A[FastAPI]
  S --> A
  E[experiment.py: test rule] --> A
  A --> P[One page]
```

## Stack

| Layer | Choice |
|---|---|
| Models | dbt-core, dbt-duckdb |
| Data | DuckDB in memory |
| Server | Python 3.11, FastAPI, Uvicorn |
| Test maths | SciPy, NumPy |
| Page | One HTML file |
| Tests | pytest, ruff |

No AI model is called.

## Run it

Needs Docker.

```bash
cd projects/paying-member-count-repair
docker build -t paying-member-count-repair .
docker run --rm -p 8080:8080 paying-member-count-repair
```

Then open http://localhost:8080. For the tests, with Python 3.11:

```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## Technical details

- **Privacy:** no accounts, nothing a visitor does is stored. The choice lives in the visitor's own page.
- **Case topics:** `stg_events` keeps the topic in one column marked restricted; no mart selects it. A dbt test fails the build on a topic word or full address in analyst tables. In BigQuery that column would carry a policy tag.
- **Limits:** Amplitude, Snowflake, Databricks and BigQuery do not run here. The 400 tests are drawn as counts, not run through the SQL. The metric is declared for dbt and not queried by the page.
- **Source repair:** the insert_id protects only for 7 days, so a reload repeated later would count twice.
- **Tests:** hand-written traps, 50 random months, the test rule, the API, `dbt build`.
- **Assumptions:** a 7 day trial, one month, one membership price, Pacific time.
- **Left out:** joining devices, chat, a metric board, sign in.
- **Main choice:** repair at the source. Warehouse only was not chosen: the analytics tool stays wrong.
- **At ten times the size:** the models would become incremental, with a lookback for late messages.
- **Where data is held and the law:** here, no real data. A real service must choose the storage region and check privacy law, such as US state laws, UK GDPR and Brazil's LGPD. This demo claims nothing about meeting them.
