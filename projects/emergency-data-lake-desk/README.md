# Emergency data lake desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://emergency-data-lake-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

People running an emergency response need to know that hospital bed, shelter, resource and
incident tables are current and correct. This desk shows what a data pipeline fixes by itself
when a feed goes wrong, where it stops for a person, and who may see which columns.

**Live demo: [emergency-data-lake-desk-demo.tanglement.dev](https://emergency-data-lake-desk-demo.tanglement.dev)**

All records are invented. The AWS services are simulated inside the app.

![Four curated tables, one held after a renamed column](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/emergency-data-lake-desk/docs/pipelines.png)

## Try it

1. On **Pipelines**, leave **Feed** on Hospital bed status and **What happens to it** on Source renames a column. Press **Run next batch**. The table turns `held` and readers keep the last good rows.
2. Open **Incidents**. Read the run log, press **Ask AI**, then **Approve column mapping**.
3. Open **Query and access**. Choose Data engineer and press **Run query**. The contact columns are withheld and the scan cost is shown. Tick **Latest batch only** and run again: less is scanned.
4. Choose Hospital liaison and the Incident log table. The query is refused.
5. Open **Change gate** and press **Check plan**. The hand-written plan is blocked with six findings. Choose the module version and check again: it passes.

## Screens

| Screen | What it does |
|---|---|
| Pipelines | State, age, quality, quarantine, schema version and job attempts for each table |
| Incidents | What went wrong, what the pipeline did, the next step and the run log |
| Query and access | A role, a table and columns, with the rows returned and the estimated scan cost |
| Change gate | Checks a Terraform plan and shows the reusable lake zone module |

## How the AI is kept honest

- **Code decides what the pipeline does.** The model is asked only after the decision, to explain it. Its text can still be wrong about the cause.
- **The model sees the run log and the decision.** No table rows are sent with them.
- **The explanation says where it came from.** A small fallback model is named as such. With no model free, a written answer for that kind of fault is shown.
- **A renamed column waits for a person.** The held batch is published after you approve the mapping. A rename that also changes units would still need checking at the source.

![A hand-written GovCloud plan blocked by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/emergency-data-lake-desk/docs/gate.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> P[Pipeline: ingest, schema check, quality check, publish]
  P --> T[(Curated tables in memory)]
  A --> R[Role and column grants, scan cost]
  A --> G[Terraform plan gate]
  A -->|run log and decision| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one HTML page |
| Infrastructure | A Terraform module for one lake zone, and an example GitLab pipeline |
| AI | An OpenAI-style model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=...   # optional
uvicorn lakeops.api:app --app-dir src --port 8080
```

The gate runs on its own: `python -m lakeops.gate plan.json`, where the file is the output of `terraform show -json`.

## Technical details

- **Automatic fixes:** a throttled job is retried with backoff, an expired source credential is rotated and the run repeated, a new column is added as nullable, and bad rows are quarantined when they are a quarter of the batch or less.
- **Simulated:** the failures, the retry waits, the credential rotation, the catalog and the column grants are all inside the app. Nothing here calls AWS.
- **Cost:** an estimate at 5 US dollars per TB scanned, with a 10 MB minimum, using invented table sizes.
- **Monitoring:** `/metrics` returns freshness, quality, quarantined rows, schema version and job attempts as text a collector can scrape.
- **Visitors:** each browser tab gets its own sample lake. The server keeps the last 100 and loses them on restart.
- **Gate limits:** six rules over the planned values. It is not a full policy engine.
- **Module:** `terraform validate` passes. It has not been applied to an AWS account.
