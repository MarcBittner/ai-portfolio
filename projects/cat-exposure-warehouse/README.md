# Catastrophe Exposure Warehouse

[![Live demo: run it on your own machine](https://img.shields.io/badge/live_demo-run_it_locally-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/cat-exposure-warehouse#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://docs.getdbt.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A property insurer must know how much it has insured in each earthquake, hurricane and flood zone, and
how much of one event it would pay itself. That answer comes from files sent by different systems, and
one bad file can quietly change it. This app loads the files, checks them, and changes the published
numbers only when the checks pass.

**Live demo: [no public address is given here, run it on your own machine](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/cat-exposure-warehouse#run-it)**

The policies, claims, partners and amounts are invented.

![Insured value and scenario loss by catastrophe zone for the May month end](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cat-exposure-warehouse/docs/main.webp)

## Try it

A load runs a real build and takes some seconds.

1. Open the page. It shows the published May numbers, with $858,200,000 as **Insured value in force** and 2 **Zones above treaty limit**.
2. Press **Load June delivery**. The run is marked **Blocked: published numbers unchanged**. It lists five failed checks with the rows behind them, and five rows under **Rows that break a rule**.
3. Press **Hold bad rows and re-run**. The run is marked **Published**, the same five rows are listed as held, and the insured value moves to $929,839,000.
4. Press **Load June resend (partner file cut off)**. It is blocked by one check, **Premium ties to each sender's control total**, which shows the declared and the received premium.
5. Open **Data model and lineage** to read what each model does, what it reads, and its **SQL**. **Reset to May** starts over.

## What it does

| Part | What it does |
|---|---|
| Accumulation by catastrophe zone | Insured value, scenario loss, and the split between reinsurers and the insurer |
| Premium and losses by peril | Written and earned premium, incurred loss and loss ratio |
| Rows that break a rule | The held or faulty records, with sender and reason |
| Load history | The last 12 runs, with the checks passed and whether each was published |
| Data model and lineage | The models with their descriptions, inputs and SQL |

## Why it is built this way

- **A blocked load leaves the published numbers alone.** Each delivery is built in a separate database file, which replaces the published one only when the models and checks are green. Limit: a check finds what it was written for. A wrong insured value on a row with the right premium still gets published.
- **A short file is caught by its total.** A cut-off file has no faulty rows, so row checks alone would pass it. The premium received is compared with the total each sender declares. Limit: only the total counts. A lost row passes if another row carries its premium.
- **Held rows come with a reason.** `int_rejected_rows.sql` names it, for example "sent twice" or "no matching policy". Limit: it knows a fixed list of faults. An unknown peril code blocks the load but is not on that list, so holding does not help.
- **A sender's odd format stays in one model.** The partner sends cents, full state names and its own peril codes, and `stg_partner_bordereau.sql` turns them into the common shape. Limit: a new sender must still be added to the models that combine the feeds.

![The blocked June load, with its failed checks and the rows that break a rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cat-exposure-warehouse/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Policy export CSV] --> S[Staging models]
  R[Partner file CSV] --> S
  C[Claims JSON Lines] --> S
  S --> I[Combined policies and claims, rejected rows] --> M[Reports by zone and peril]
  I --> T{dbt tests}
  T -->|green| D[(Published DuckDB file)]
  T -->|failed| K[Published file stays]
  M --> D --> A[FastAPI] --> B[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| Models and checks | dbt Core with the DuckDB adapter, SQL |
| Database | DuckDB, one file per build |
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Tests | pytest, running the real dbt build |

## Run it

Needs Python 3.11 or later. Start in the root of the repository. The app loads May when it starts, which takes some seconds.

```bash
cd projects/cat-exposure-warehouse
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn catwarehouse.app:app --port 8080   # then open http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in. Visitors share one copy of the data.
- **Storage:** set `WAREHOUSE_HOME` to choose the folder. The app clears its data there at each start.
- **Size:** 10 models, one seed with the treaty terms and 10 checks. A delivery holds 390 to 420 policies from the insurer and up to 261 rows from the partner.
- **Model limits:** the event scenario is one flat damage ratio per peril and one layer of reinsurance. It is not a catastrophe model. Both months are valued as of 30 June 2026.
- **Tests:** the blocked load, held rows, the cut-off file, the reinsurance split and the lineage.
- **Not included:** a cloud warehouse, a scheduler, and corrected files sent back by a partner.
