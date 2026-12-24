# Drug Cost Driver Marts

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drug-cost-driver-marts-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)
[![PySpark](https://img.shields.io/badge/PySpark-E25A1C?logo=apachespark&logoColor=white)](https://spark.apache.org/)
[![Airflow](https://img.shields.io/badge/Airflow-017CEE?logo=apacheairflow&logoColor=white)](https://airflow.apache.org/)

A pharmacy benefits team is asked why drug spend went up and where it could come down. The
answer depends on a price file from another company, and that file arrives with mistakes. This
app checks and cleans the file, waits for a person when a price looks wrong, and explains the change.

**Live demo: [drug-cost-driver-marts-demo.tanglement.dev](https://drug-cost-driver-marts-demo.tanglement.dev)**

The drugs, plans, people and claims are invented.

![The change in drug spend after publishing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drug-cost-driver-marts/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Run pipeline**. Three checks fail on the file as received. Cleaning fixes two of them. One Dostrel price is still about 31 times the last one, so publishing is blocked.
2. Type a reason in the **Reason** box and press **Keep previous price and publish**. Spend is up $154,957: price $55,669, volume $79,817 and mix $19,471.
3. Read **Cost-saving opportunities**. Moving Arvelix pen to its lower-cost equivalent is worth $274,658 a quarter.
4. Press **Arvelimab-adbx pen** in the drivers table and set **Signed in as** to **ML engineer**. Names, member numbers, birth dates, ZIP and fill dates read "masked". The **Access log** records the read.
5. Press **Show client extract**. Groups under 11 members read "withheld".

## What it does

| Part | What it does |
|---|---|
| Is the vendor's price file fit to use? | Runs three checks before and after cleaning, and asks a person about a price jump |
| What drove the change in plan paid, Q2 to Q3 | Splits the change into price, volume and mix for each drug |
| Cost-saving opportunities | Prices the brand's days at its lower-cost equivalent |
| Claims and patient data | Shows the largest claims for a drug, masked by role |
| What leaves the company | Totals by plan and class, with small groups withheld |
| Data dictionary | Lists each column with its meaning and patient-data tag |

## Why it is built this way

- **Cleaning fixes only what has one right answer.** It repairs drug codes and drops repeated rows. A price more than 5 times the one before waits for a person with a reason. A sudden fall is not caught: a price cut to a hundredth was published.
- **Each claim takes the price in effect on its fill date.** A price file dated later leaves last quarter alone. A file dated back into last quarter does change it. These list amounts are separate from the paid amounts that explain the change.
- **Price, volume and mix add up to the change.** They are measured per day of therapy, because pens and tablets cannot be added as units. A dbt test checks the sum. A drug with claims in only one quarter breaks it, and only dbt and the tests notice. The page does not.
- **Masking reads a tag on the column.** The tag sits in the dbt schema file, and a column missing from that file is treated as an identifier. A column listed there without a tag stops the request with an error. The role is picked from a list, so this shows the rule and does not protect real data.

![Patient columns masked for the ML engineer role, with the access log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drug-cost-driver-marts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Vendor price file] --> K1[Three checks] --> C[Clean]
  C --> K2[Same three checks]
  K2 -->|price jump| H[Person keeps previous price] --> C
  K2 -->|pass| M[dbt models run on DuckDB]
  L[Claims and members] --> M
  M --> D[Drivers and savings]
  M --> R[Masking by role]
  M --> X[Client extract]
  D & R & X --> P[FastAPI page]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.12 in the image, FastAPI |
| Data | DuckDB, with dbt models in SQL |
| Large volumes | A PySpark version of the cleaning and the price join |
| Schedule | An Airflow DAG for a nightly run |
| Tests | pytest and dbt tests |

## Run it

Needs Python 3.11 or later, and Java 17 or later for the PySpark test. The page itself needs neither Java nor Airflow.

```bash
cd projects/drug-cost-driver-marts
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest --ignore tests/test_dag.py
uvicorn drugcost.app:app --port 8080   # http://localhost:8080
```

The Airflow test needs its own environment, because Airflow pins its packages. `ci.sh` shows the steps.

## Technical details

- **Data:** 10,700 claims and 26 price rows, generated in `data.py`. Visitors share one copy, and a restart resets it.
- **Privacy:** groups under 11 members are blank in the extract. That does not stop someone from working a group out by subtracting it from another total. The access log keeps the last 50 reads in memory.
- **Same SQL in two places:** the page runs the files in `dbt/models` directly. It does not run dbt.
- **Tests:** they cover the blocked file, the held price, masking, small groups and the column tags. `dbt build` and the PySpark job must match the page's figures.
- **Limits:** the page accepts five characters as a reason, even five spaces.
- **Not included:** sign-in, a cloud warehouse, and a Spark or Airflow cluster behind the page.
