# Patient feed publish gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://care-data-publish-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)
![Apache Airflow](https://img.shields.io/badge/Apache_Airflow-017CEE?logo=apacheairflow&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-222222?logo=duckdb&logoColor=FFF000)

Care advocates work from patient and visit files that partners send overnight. If a file
arrives doubled, stale or cut off, the wrong list reaches the people helping patients. This
app tests each night's load and serves it through a data API only when the tests pass.

**Live demo: [care-data-publish-gate-demo.tanglement.dev](https://care-data-publish-gate-demo.tanglement.dev)**

All patients, advocates and visits are invented.

![A doubled file fails one dbt test and the night is held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-data-publish-gate/docs/gate.webp)

## Try it

1. Leave **What arrives from the partner** on `File sent twice` and press **Run pipeline**. `dbt_test` turns red, `publish` says "did not run", and the failed test lists the repeated visit ids.
2. Read the line under **What the data API returns now**: `data_as_of 2026-03-17` and `newer_night_held: true`. The API is still serving the night before.
3. Choose `Clean night` and press **Run pipeline**. The five tasks turn green and `data_as_of` moves to `2026-03-18`.
4. In **Or type your own visit note**, enter `SSN 000-11-2222` and press **Run pipeline**. The night is held by `no_identifiers_in_notes`, which names the visit and the kind of identifier.
5. Press **analyst**, **product**, then **no role**. The columns change with the role, and a request with no role gets a 403.

## What it does

| Part | What it does |
|---|---|
| Feeds | Generates a patient file and a visit file, clean or broken in one of six ways |
| Contract check | Compares each file's columns with the agreed list |
| dbt models | Two staging models and three marts: patients, visits, advocate caseload |
| dbt tests | Unique and not-null keys, known patients and statuses, fresh data, row volume, identifiers in notes |
| Publish | Hands the marts to the API when the checks pass |
| Data API | `GET /api/v1/patients` and `/api/v1/patients/{id}`, shaped by role |

## Why it is built this way

**A failed check stops the run before publish.** The publish step is reached only after the contract check and the dbt tests pass, and the API otherwise keeps the last good night and flags it. The limit: a fault that no check looks for gets through.

**The app runs the SQL that dbt compiled.** The image build runs `dbt compile` and saves the model and test SQL. A test also runs real `dbt run` and `dbt test` on a clean and a doubled file. The limit: the live page executes that SQL itself on DuckDB, without the dbt runner.

**One function decides which patient fields a role sees.** An advocate gets names and phones for their own patients, an analyst gets a hashed key and birth year, and product gets counts by state. The limit: the role is a request header, so there is no real sign-in.

**The identifier test reports the kind, not the value.** Its SQL selects the visit id and a label such as `social security number`. The limit: it matches three shapes (SSN, US phone, email), so a name or a diagnosis in a note passes.

![The data API returns the last good night to a care advocate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-data-publish-gate/docs/roles.webp)

## Architecture

```mermaid
flowchart LR
  F[Partner files] --> E[extract_feeds] --> C[check_contracts] --> R[dbt_run] --> T[dbt_test] --> P[publish]
  C -- fail --> H[Night held]
  T -- fail --> H
  P --> A[FastAPI data API]
  H -- last good night --> A
  A --> U[advocate, analyst, product]
```

## Stack

| Layer | Choice |
|---|---|
| Orchestration | Apache Airflow DAG, `dags/care_feeds_nightly.py` |
| Transformation and tests | dbt with the DuckDB adapter |
| Warehouse | DuckDB, standing in for Snowflake |
| Data API | FastAPI and Uvicorn |
| Page | One HTML file, plain JavaScript |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
python -m caregate.compile
uvicorn caregate.api:app --port 8000
```

Open `http://localhost:8000`. Run the tests with `pytest -q`.

## Technical details

- **Airflow:** the DAG runs `extract_feeds`, `check_contracts`, `dbt run`, `dbt test` and `publish`. It was run with `airflow dags test` on Airflow 3.4.1: a clean batch published, and a doubled file failed at `dbt_test` with nothing published. CI does not install Airflow. The live page runs the same steps in one request.
- **State:** each run uses its own in-memory warehouse. Run results are held in memory, the newest 200, and are lost on restart.
- **Data:** generated from fixed seeds, dated March 2026. Phone numbers use the 555-01 range.
- **Notes:** a typed note is at most 200 characters and is not returned by the API. Do not type real information.
- **Checks:** freshness means a completed visit dated the night being loaded. Volume means at least 80% of the previous night's visit rows.
- **Not included:** Snowflake, Terraform, authentication, alerting and incremental models. The SQL has not been run on Snowflake, and `regexp_matches` would need its Snowflake equivalent.
- **Tests:** each broken batch, the role fields, refusals, the held-night response, and the dbt command line.
