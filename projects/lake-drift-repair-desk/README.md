# Lake Drift Repair Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lake-drift-repair-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A product release renames a column. The job still succeeds, but reports on the data lake go empty
without an error. This desk shows the engineer on call which tables answer
wrongly, tries each repair on a copy, and runs the one that passes.

**Live demo: [lake-drift-repair-desk-demo.tanglement.dev](https://lake-drift-repair-desk-demo.tanglement.dev)**

All hospitals, counties and records are invented.

![Tables ranked by what readers get, with the broken hospital beds table open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lake-drift-repair-desk/docs/screenshot.png)

## Try it

1. Look at `hospital_beds`. The monitor says the job succeeded. Readers get **No rows** for the hospitals to divert ambulances from. Up to the last good run there were 8.
2. Press **Go to the repair**, then **Suggest the match**. Two new columns have equally likely names. In 80 of 80 rows `beds_available_staffed` is close to what the same hospital had before. The other one is in 0.
3. Press **Try every repair**. Running the job again counts rows twice. Changing the table breaks the good runs and GovCloud. Only **Rewrite the new files** passes.
4. Press **Run it, but crash halfway**. Two files are written, one is half written, and readers still see the old files. **Resume the repair** keeps the two and writes the rest. The list now names 10 hospitals.
5. Open `resource_requests` and press **Try every repair**. This time the advice is the opposite: **Change the table**.

## What it does

| Part | What it does |
|---|---|
| What the monitor says / What readers get | Puts job status beside what the queries return, worst table first |
| What the files hold, run by run | Compares each Parquet file with the table's Terraform definition |
| Try every repair | Carries out up to four repairs on copies and lists each check |
| Run the safe repairs | Runs only what passes its checks and just adds a column |
| The change to review | Shows the Terraform diff and the landing rule |
| Check your own | Lands your JSON lines or CSV as a run, or compares an edited table |

## How the AI is kept honest

- **Values decide, not names.** A new column replaces a missing one when at least 80% of its rows sit near the same record's earlier values, 20 points ahead of the next column. If two fit equally well, the desk says so and a person asks the source team.
- **The model only proposes.** With `LLM_GATEWAY_URL` set, a language model suggests the match and explains it. If its match differs from what the values show, it is dropped. Its reason is shown unchecked.
- **It works without a model.** Without a usable answer, the rules answer and the screen says so.
- **A failed trial blocks the button.** The server tries a repair again before running it and refuses one that fails. Two exceptions are labelled: holding new runs back for now, and keeping rows that do not fit apart.
- **A crash leaves readers alone.** The crash button is a planned stop halfway through a file. New files are written beside the old ones, with a journal and a checksum for each. Readers switch in one file replacement at the end. AWS Glue would need one update per partition.

![The four repairs and their checks, with rewriting the new files as the advice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lake-drift-repair-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser tab, keeps the list of steps] --> A[FastAPI replays the steps]
  A --> T[Terraform table definitions]
  A --> P[Parquet files in a temporary folder]
  P --> D[DuckDB with Athena reading rules]
  T --> D
  D --> C[Trials and checks]
  A -->|optional| M[Language model]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Data | Parquet files, DuckDB |
| Table definitions | Terraform, read with `python-hcl2`; landing rules in YAML |
| Screen | HTML, CSS and JavaScript without a build step |
| Tests | pytest |

## Run it

Needs Python 3.11, or Docker.

```bash
cd projects/lake-drift-repair-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn lakedesk.main:app --port 8080
```

## Technical details

- **Reading rules:** a column missing from a file reads as empty, a narrower number is widened, and another difference in type is an error. They follow the Athena documentation and are written in `src/lakedesk/lake.py`. No AWS account is used. The monitor is a stand-in that knows job status and data age.
- **GovCloud:** each table has one sample file in the old shape, standing for an account that gets releases later. A repair must read that file too. Only the rule would move between accounts, not rows.
- **Privacy:** your steps, including pasted records, stay in the browser tab. The server replays them in a temporary folder for each request and deletes it.
- **Model settings:** `LLM_GATEWAY_URL`, and if needed `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT`. The model sees column names, types and match counts, not rows.
- **Limits:** 2,000 records and 40 columns in a batch, 40 steps in a tab. Flat records only. The sample clock stands still.
- **Tests:** hand-worked cases for each kind of drift, the crash, a damaged file and the undo.
- **Not included:** sign-in, live AWS calls, Iceberg tables, duplicate rows that the source itself sent.
