# Patient feed publish gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://care-data-publish-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-222222?logo=duckdb&logoColor=FFF000)

Care advocates work from patient and visit files that partners send overnight. If a file
arrives doubled, stale or cut off, the wrong list reaches the people helping patients. This
app tests each night's load and serves it through a data API only when the tests pass.

**Live demo: [care-data-publish-gate-demo.tanglement.dev](https://care-data-publish-gate-demo.tanglement.dev)**

All patients, advocates and visits are invented.

![A doubled file fails one dbt test and the night is held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-data-publish-gate/docs/main.webp)

## Try it

1. Leave **What arrives from the partner** on `File sent twice` and press **Run pipeline**. `dbt_test` turns red, `publish` says "did not run", and the failed test shows three of the repeated visit ids.
2. Read the line under **What the data API returns now**: it shows data_as_of 2026-03-17 and newer_night_held: true. The API is serving the night before.
3. Choose `Clean night` and press **Run pipeline**. The five tasks turn green and `data_as_of` moves to 2026-03-18.
4. In **Or type your own visit note**, enter SSN 000-11-2222 and press **Run pipeline**. The night is held by `no_identifiers_in_notes`, which names the visit and the kind of identifier.
5. Press **analyst**, **product**, then **no role**. The columns change with the role, and **no role** shows a 403.

## What it does

| Part | What it does |
|---|---|
| Feeds | Generates a patient file and a visit file, clean or broken in one of six ways |
| Contract check | Compares each file's column names with the agreed list |
| dbt models | Two staging models and three marts: patients, visits, advocate caseload |
| dbt tests | Unique keys, known patients and statuses, fresh data, row volume, identifiers in notes |
| Publish | Hands the patient and caseload marts to the API when the checks pass |
| Data API | `GET /api/v1/patients`, shaped by role, and `/api/v1/patients/{id}` for an advocate. The page table shows the first 8 rows |

## Why it is built this way

- **A failed check stops the run before publish.** The publish step comes after the contract check and the dbt tests, and a failure returns early. A query for a held run gets the previous night, marked newer_night_held. The limit: a fault that no check looks for gets through.
- **The app runs the SQL that dbt compiled.** The image build runs `dbt compile` and saves the model and test SQL. A test also runs real `dbt run` and `dbt test` on a clean and a doubled file. The limit: the live page executes that SQL itself on DuckDB, without the dbt runner.
- **One function decides which patient fields a role sees.** An advocate gets names and phones for patients on their caseload, an analyst gets a hashed key and birth year, and product gets counts by state, hidden when under 5. The limit: the role and advocate are request headers with no sign-in, and the key is an unsalted hash that can be guessed back.
- **The identifier test reports the kind, not the value.** Its SQL selects the visit id and a label such as `social security number`. The limit: it matches a few written shapes of SSN, US phone and email. An SSN typed without dashes passes, and so does a name or a diagnosis.

![The data API returns the last good night to a care advocate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-data-publish-gate/docs/after.webp)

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
| Orchestration | An Airflow DAG file, `dags/care_feeds_nightly.py` |
| Transformation and tests | dbt with the DuckDB adapter |
| Warehouse | DuckDB |
| Data API | FastAPI and Uvicorn |
| Page | One HTML file, its own script |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
python -m caregate.compile
uvicorn caregate.api:app --port 8000
```

Open http://localhost:8000. Run the tests with `pytest -q`.

## Technical details

- **Airflow:** the DAG chains `extract_feeds`, `check_contracts`, `dbt_run`, `dbt_test` and `publish`, daily at 03:00. The live page runs the same steps in one request, as drawn above. The DAG's publish writes published.json, which the data API does not read.
- **State:** each run on the page uses its own in-memory warehouse. Run results are held in memory, the newest 200, and are lost on restart. A run does not change queries without a run id.
- **Data:** generated from fixed seeds, dated March 2026. Phone numbers use the 555-01 range.
- **Notes:** the page caps a note at 200 characters. A longer one posted directly is refused, and the error reply repeats it. Do not type real information.
- **Checks:** freshness fails when the newest completed visit is older than the night loaded, so a file with no completed visits passes. A missing value loads as the text None, which not-null tests miss. Volume means at least 80% of the previous night's visit rows.
- **Not included:** a cloud warehouse, authentication, alerting and incremental models. The SQL is written for DuckDB.
- **Tests:** run `pytest -q`. They cover the broken batches, roles, refusals and dbt.
