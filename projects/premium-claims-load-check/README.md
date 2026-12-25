# Premium and claims load check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://premium-claims-load-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A specialty insurer gets premium and claim files each month from the company that sells its
policies. A wrong policy number or date can quietly change the loss ratio. This app loads the
files, holds rows that fail its checks, and compares what arrived with what was loaded.

**Live demo: [premium-claims-load-check.demo.tanglement.ai](https://premium-claims-load-check.demo.tanglement.ai)**

All policies, claims and amounts are invented.

![Loss ratio cards, the program table and the held rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/premium-claims-load-check/docs/main.webp)

## Try it

1. Press **Reset sample data**. September and October are loaded and the **Held rows** card reads 1.
2. Press the button "Load November files". The **Loss ratio** card moves and **Held rows** reads 5.
3. Under **Held rows**, find claim CL-11-003, "No accepted policy has this number". The policy number field already holds a likely match. Press **Correct and reload**. The claim leaves the list and the loss ratio rises.
4. Under **Control totals: did every dollar arrive?**, read the **Difference** column. It shows 0.00 on each line.
5. On claim CL-10-002, "Negative amount", delete the minus sign in the paid amount and press **Correct and reload**. The claim loads, and the October claims file now shows a difference of -2,142.88, because the sender's total counted the negative figure.

## What it does

| Part | What it does |
|---|---|
| Summary cards | Loss ratio, earned premium, incurred losses, held rows and whether control totals tie |
| Loss ratio by program | Written and earned premium, paid and incurred losses, claim count and loss ratio |
| Held rows | The reason each row is held, with fields to correct it. A repeated policy has none |
| Control totals | Rows and amounts sent, loaded and held for each file, with a link to the file |
| Semantic model measures | Six DAX measures read from a model file, and the SQL behind the program rows |

## Why it is built this way

- **A failed row is held, not dropped.** It is listed with a reason and left out of the report. Limit: only the checks in the SQL hold a row, and they do not check the state or program code. An extreme corrected amount can break the page until a reset.
- **Loading rebuilds from the files.** Each action builds the tables again from the monthly files plus the saved corrections, so a month is not added twice. Limit: the files are generated in code, and corrections live in server memory until a reset or restart.
- **Loaded and held amounts are summed in whole cents.** Their sum is compared with the sender's total for each file. Limit: the comparison is per file, so two corrections that offset each other still read 0.00.
- **A suggested policy number is only filled in.** A person presses the button. Limit: a suggestion appears only when one accepted policy in the same program has the same sequence number and the same characters in another order.

![A corrected amount shows as a difference in the control totals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/premium-claims-load-check/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Monthly premium and claim rows] --> R[Raw rows as text]
  C[Saved corrections] --> R
  R --> T[Typed rows, amounts in cents]
  T -->|fails a check| H[Held rows with a reason]
  T -->|passes| S[Star schema]
  S --> P[Report by program]
  M[Model file with DAX measures] --> U[Web page]
  P --> U
  H --> U
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or later, FastAPI |
| Data | SQLite in memory, with the checks and the star schema written in SQL |
| Model | A short TMDL file with tables, relationships and DAX measures |
| Page | One HTML file, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn claimload.app:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Layers:** raw rows as text, then typed rows split into loaded and held, then `fact_premium`, `fact_earned`, `fact_claim`, `dim_program` and `dim_month`. The SQL is in `src/claimload/sql/`.
- **Earned premium:** by days on risk for dates written as year-month-day, one row per policy per month. Each month is rounded as a running total.
- **Loss ratio:** paid losses plus case reserve, divided by earned premium.
- **Measures:** the page shows the DAX from `model/premium_claims.tmdl`. The DAX is not run. SQL computes the program rows, and Python adds them into the total row.
- **Cleaning:** state codes are upper-cased, spaces around policy numbers are trimmed and commas are removed from amounts.
- **Privacy and limits:** there is no sign-in. Visitors share one set of loaded months and corrections, so another visitor can change what you see.
- **Tests:** they cover control totals, the planted November faults, a correction, earned premium, and that the tables and columns used in the DAX and relationships exist.
- **Not included:** Fabric, Data Factory or Power BI.
