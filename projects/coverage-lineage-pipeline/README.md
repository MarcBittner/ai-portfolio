# Coverage data you can trace

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://coverage-lineage-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Insurance carriers describe policy coverage in different shapes, and the teams using it need one
answer they can check. This app turns three sample feeds into one coverage table, holds back
rows with errors, and shows where each value came from.

**Live demo: [coverage-lineage-pipeline-demo.tanglement.dev](https://coverage-lineage-pipeline-demo.tanglement.dev)**

The insured businesses and policies are invented.

![Published coverage rows with one row traced back to its source record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coverage-lineage-pipeline/docs/main.webp)

## Try it

1. Open the page. The top card shows 10 records in, 7 published and 3 rejected, with a count for each rule that failed.
2. Under **2. Published coverage**, click the first row. You see the raw record and part of its hash, then each field with the raw value and the step applied to it.
3. Under **Reference data as of**, press **2026-06-01**. The same carrier code now maps to a different coverage type on policy C-5500, and the row shows version v2.
4. Under **3. Rejected at the quality gate**, click policy A-1002. Its limit is negative.
5. Under **4. Change the contract safely**, press **Add optional field "naic_code"** for a compatible change, then **Rename limit_usd to limit** for a breaking one with its reasons.

## What it does

It is one page with numbered parts.

| Part | What it does |
|---|---|
| Run the pipeline | Choose the reference date; see records in, published, rejected, failures by rule and published counts by feed |
| Published coverage | The rows a consumer would get; click one to trace it |
| Rejected at the quality gate | Rows with an error; click one to see the failed rule |
| Change the contract safely | Compare three proposed field changes with the current version |

The rules reject a row whose carrier code maps to no coverage type, whose limit is empty or is a number of zero or less,
or whose expiry date is not after the start date. On its own, an empty deductible is a warning, and the row is still published.

## Why it is built this way

- **Code mappings carry dates.** A carrier code can change meaning, so each mapping has a start date, a version and an optional end date. The limit: in the sample data a single code changes.
- **A row with an error is kept out of the published table.** It stays in the rejected list, and a click shows the reason. The limit: a limit written as n/a, or a date that cannot be read, is not rejected. It stops the whole run with an error. A limit written as nan or inf passes the limit rule.
- **The published shape has a version.** A checker reports removed fields, changed types and new required fields as breaking. The limit: it does not notice a required field becoming optional, or a number-or-empty field narrowed to only one of the two.
- **Source fields keep their history.** For each one the app records a raw field name, the raw value and a step label fixed per feed. A mapped coverage type gets the word code in place of the field name, and a null value is stored as the text None. The limit: the feeds are records written in code, so the hash is of that record and not of a delivered file.

![A rejected row with its failed rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coverage-lineage-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Three sample feeds in code] --> E[Field mapping]
  R[Dated code mappings] --> S[(SQLite in memory)]
  E --> Q[Code lookup and quality rules]
  S --> Q
  Q --> S
  S --> A[FastAPI]
  A --> B[Browser page]
  A --> C[Contract checker]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Store | SQLite from the standard library, held in memory |
| Page | One HTML file with its script inline |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. From a clone of the repository:

```bash
cd projects/coverage-lineage-pipeline
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn coverage_lineage.api:app --port 8080
```

Then open port 8080 on your own machine.

## Technical details

- **Feeds:** records shaped like a CSV export, a JSON API and an ACORD form. No file is parsed; they are Python dictionaries.
- **Pipeline:** it rebuilds the whole store when coverage, quality, trace or reference data is asked for.
- **API:** the data routes are `GET /api/coverage`, `/api/quality`, `/api/contract`, `/api/reference`, `/api/trace/{coverage_id}`, `POST /api/contract/check` and `GET /health`.
- **Tests:** they cover the rejections, dated mappings, tracing of published rows, number and date formats, and the contract comparison.
- **Privacy:** the app code writes nothing to disk. The web server can still print request addresses in its log.
- **Not included:** real carrier feeds, a scheduler, a database that persists, and sign-in.
