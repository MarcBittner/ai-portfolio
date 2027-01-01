# Which numbers can we use this morning?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://morning-numbers-hold-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

A lender's data team finds at 7 AM that one of last night's files changed without notice. This app
holds only the numbers that depend on the broken part. The rest can be used at 8.

**Live demo: [morning-numbers-hold-check.demo.tanglement.ai](https://morning-numbers-hold-check.demo.tanglement.ai)**

The lender, its loans, borrowers and money are made up.

![Twelve numbers in three team cards, four of them held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/morning-numbers-hold-check/docs/screenshot.png)

## Try it

1. Press **Check last night's files**. You read "8 of 12 numbers are good from last night. 4 are held and still show Monday's."
2. Press **Borrowers to call today**. It reads who paid enough, and that reads the amount, which is gone. The number never shows the amount.
3. Leave **the same as before under a new name** chosen and press **Approve this repair**. It is refused: $1,240.00 short of the bank, and 31 borrowers who had paid in full would be on today's call list.
4. Choose **the payment without the late fee** and press **Approve this repair**. It adds up to the cent, and all 12 numbers are from Tuesday night.

**Reset sample data** starts over. **How often is this right?** runs the count.

## What it does

| Part | What it does |
|---|---|
| Four files | Loans, payments, applications and the bank's deposits. The changed one is marked |
| Twelve numbers | Cards for Credit, Finance and Operations. Each says which night it is from |
| Behind a number | The path back to the file, the SQL, and why it is good or held |
| Repair | Three readings of the new column. The sum must match, and a JSON log keeps who said yes, which reading, when and the three sums |
| Count | 20 prepared changes, compared with holding everything built from the failed file |

## Why it is built this way

- **A number can depend on a column it never shows.** SQLite's `set_authorizer` callback reports each column a statement reads, conditions included. A join written with `USING` or `NATURAL` reports none, so the code refuses it.
- **Good has to be earned.** What a number reads must arrive as agreed and pass its checks. A check is a query for failing rows.
- **The bank is the outside witness.** A new meaning under a fitting name and type passes every type check. The sum of the deposits does not.
- **One number, one night.** A held number is Monday's whole figure, never a mix.
- **The count shows both faults.** On 20 changes not used to settle the checks (240 answers), 3 of 37 wrong numbers got through and 23 of 203 good ones were held for nothing. Holding by file let 3 through and held 52 for nothing. That is the price of holding by file. The 3 that got through come from two loans swapping their states, which no check here can see.

![A held number with its path and SQL](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/morning-numbers-hold-check/docs/detail.png)

## Who runs it this way

Opened on 2027-01-01.

- [OpenLineage column lineage](https://openlineage.io/docs/spec/facets/dataset-facets/column_lineage_facet): an output can depend on a column INDIRECT, for example through a FILTER, without being derived from it.
- [dbt node selection](https://docs.getdbt.com/reference/node-selection/methods): `source:name.table+` runs all models downstream of that table. This is the usual way the count compares with.
- [dbt data tests](https://docs.getdbt.com/docs/build/data-tests): a test is a query for failing records and passes with none.
- [dbt model contracts](https://docs.getdbt.com/docs/mesh/govern/model-contracts): a removed column or changed data type is a breaking change. A changed meaning under a fitting type is neither.
- [Airflow Dag runs](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dag-run.html): a failed task is cleared and run again for its scheduled date.
- [SQLite authorizer](https://www.sqlite.org/c3ref/set_authorizer.html) and [Python's `set_authorizer`](https://docs.python.org/3.11/library/sqlite3.html): the callback is called for column reads while a statement is compiled.

In a real platform (none of this runs here):
Files would land in S3. The checks would be dbt tests and the twelve numbers dbt models.
The repair would be a cleared Airflow task, with the column list from warehouse or dbt metadata.

## Architecture

```mermaid
flowchart LR
  P[One page] --> A[api.py]
  A --> E[engine.py: hold and repair]
  E --> C[checks.py]
  E --> T[trace.py: set_authorizer]
  S[steps.py: SQL as parts] --> T
  S --> E
  F[data.py: made-up files] --> E
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | SQLite in memory, through the `sqlite3` module |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim-bookworm` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/morning-numbers-hold-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn morninghold.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no names are in any file, only loan numbers. A cookie keeps each visitor's state apart. No uploads, no typed text, no sign-in.
- **Limits:** state is in memory for the last 300 visitors and is lost at restart.
- **Data:** built from a fixed seed. Money is counted in whole cents.
- **Tests:** all twelve numbers against six loans added by hand, plus the refusals and a failed load.
- **Assumptions:** the bank's list is correct and Monday's numbers were good.
- **Left out:** any AI model, own files, charts over time, alerts and reports to regulators.
- **Main choice:** dependencies come from the database. The option not taken was reading the SQL text with a parser.
- **At ten times the size:** keep the dependencies in a stored graph, check only changed partitions, and move the state out of memory.
- **Personal data:** the demo holds none. A real system would hold borrower data under privacy and reporting law, which was not researched here.
