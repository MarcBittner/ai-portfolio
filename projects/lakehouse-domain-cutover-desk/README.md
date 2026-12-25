# Lakehouse cutover desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lakehouse-domain-cutover-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A company is moving a daily revenue report from an old nightly SQL job to a data
lakehouse, and the new numbers differ from the old ones. This desk runs the new pipeline,
shows the reason for each difference and waits for sign-off before approval.

**Live demo: [lakehouse-domain-cutover-desk.demo.tanglement.ai](https://lakehouse-domain-cutover-desk.demo.tanglement.ai)**

All customers, orders and figures are invented.

![Old and new revenue side by side with the reason for each difference](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lakehouse-domain-cutover-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Run pipeline**. Fourteen raw order rows end as ten clean ones, two orders are listed with the rule they failed, and six revenue figures need sign-off.
2. Press **Sign off** on each of those six rows.
3. In the governance table, set `tax_id` to `personal`. The gate at the top reads "Ready for approval".
4. Under **Read as**, compare `Data owner` with `Sales analyst, west`. The analyst sees the west customer alone, with name and tax id hidden and the email cut to its domain.
5. Press **Approve promotion**, then pick `governance.sql` under **File** to read the masks and grants.

## What it does

| Part | What it does |
|---|---|
| Medallion run | Turns raw order files into clean orders and daily revenue, and lists dropped orders |
| Reconciliation | Compares each day and region with the old report and names the causes |
| Governance | Sets a classification per customer column and shows what a role reads |
| Databricks bundle | Drafts the pipeline, job, masks, grants and deploy workflow files |
| Promotion to prod | Shows the blockers and takes the approval |

## Why it is built this way

- **A difference counts as explained only when its causes add up.** Otherwise it reads "unexplained" and cannot be signed off. The limit: the causes are coded for the kinds of old-job behaviour in this data.
- **Revenue stays with the region held on the order date.** A customer who moves does not shift past revenue. The limit: an order dated before the customer's first record takes that first region.
- **Approval is refused while a blocker is open.** Blockers are a run not made, an unexplained or unsigned difference and an unclassified column. The limit: approval sets a flag and deploys nothing.
- **In the desk, an unclassified column is masked for each role.** The limit: the drafted SQL writes only a comment for such a column, and the files can be read before approval.

![The customer table as a regional sales analyst reads it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lakehouse-domain-cutover-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One web page] --> A[FastAPI app]
  A --> D[(DuckDB in memory)]
  D --> R[Reconciliation]
  R --> G[Promotion gate]
  A --> K[Bundle writer]
  K --> F[Databricks bundle files]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Data | DuckDB for the bronze, silver and gold SQL |
| Page | One static HTML file with plain browser script |
| Output | YAML, PySpark and SQL files for Databricks |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
pip install ".[dev]"
pytest
uvicorn cutdesk.app:app --port 8080
```

## Technical details

- **Shared SQL:** the bundle's customer, latest order and revenue queries are built from the same strings the desk runs. Its known-customer rule and its masks are written separately.
- **Privacy in the drafted SQL:** the row filter and masks sit on `silver_customers`, while the grant covers the whole schema. The raw customer table would stay readable, so fix this before any real use.
- **Sign-in:** there is none. **Read as** is a picker, not a permission.
- **Data:** state is in memory and shared by visitors. A restart or **Reset sample data** starts over.
- **Tests:** they cover row counts, dropped orders, the reconciliation, the gate, the masks and that the drafted YAML and Python parse.
- **Not included:** the bundle has not been run against a Databricks workspace, and there is no Terraform.
