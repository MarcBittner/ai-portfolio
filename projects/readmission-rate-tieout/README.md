# Readmission Rate Tie-Out

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://readmission-rate-tieout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A hospital dashboard says 14.2% of patients came back within 30 days. The hospital's own records in
Epic Clarity say 12.7%. This app compares the two stay by stay, says why each wrong stay is wrong and
where to fix it, and makes no release files until every stay matches.

**Live demo: [readmission-rate-tieout-demo.tanglement.dev](https://readmission-rate-tieout-demo.tanglement.dev)**

The hospital, patients and encounters are invented.

![The dashboard rate next to the Clarity rate, with seven reasons for the gap](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/readmission-rate-tieout/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. **Tableau dashboard** reads 14.2%, **Epic Clarity** 12.7%, and the banner says **Do not publish**.
2. In the row **Stay repeated by a join**, press **Fix in SQL**. Both rates now read 12.7%, 52 of 408. The banner still says **Do not publish**: 23 stays are wrong and cancel out. Cardiology looks within its 15% goal and is really over it. Press **Create release files** and it is refused.
3. Open **Planned return counted** to see the encounters, both sides of the record and the SQL change. Then press "Fix all 3 in SQL" above the list.
4. Seven stays are left. Their fault is in the nightly load, not in the report SQL. Press **Replay missed load**. Two stays remain, because a removed row has no update date to follow. Press **Remove deleted stays**.
5. The banner says **Safe to publish**. Press **Create release files** and download the view, the rows for Tableau and the tie-out record.

Then break it yourself: edit the SQL and press **Run and compare**, or set **Discharge month** to November 2026.

## Screens

| Screen | What it does |
|---|---|
| Readmission report | Runs the report SQL, explains the gap, shows each unit against its goal, applies fixes and makes the release files |
| Your own extracts | Compares two pasted sets of rows and names what the wrong rows have in common |

## Why it is built this way

- **Equal totals are not proof.** The comparison is made per encounter, so errors that cancel out still block the release. The server runs the whole check again when you press **Create release files**.
- **Causes come from the records, not from reading the SQL.** Each wrong stay is looked up in Clarity and in the warehouse, so your own SQL is explained too. There are 16 known causes. If none fits, the row is listed as **Not explained** and blocks.
- **The corrections add up to the gap.** Each wrong row has one cause and one correction. Added in order, they lead from the dashboard rate to the Clarity rate.
- **Report faults and load faults are kept apart.** A stay that is missing or outdated is traced to the nightly run that failed.
- **A month can be too early.** November ties out, but its patients can return until 30 December and Clarity is loaded to 9 December.

![The rates match by luck while units are on the wrong side of their goal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/readmission-rate-tieout/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: SQL, definition, repairs run] --> A[FastAPI]
  A -->|report SQL| P[Own process with memory and time limit]
  P -->|read only| W[(DuckDB: warehouse copy)]
  A -->|agreed measure| C[(DuckDB: Clarity)]
  W --> E[Stay by stay comparison]
  C --> E
  L[Nightly load log] --> E
  E --> G{Any wrong stay, or month too early?}
  G -->|yes| B
  G -->|no| R[View, rows for Tableau, tie-out record]
```

## Stack

| Layer | Choice |
|---|---|
| Report and control queries | SQL, written in syntax meant for Snowflake and DuckDB alike |
| Server | Python 3.11, FastAPI |
| Data | Two DuckDB databases: Clarity in memory, the warehouse copy in a temporary file |
| Page | Plain HTML, CSS and JavaScript, no build step |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer, or Docker.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests
python -m pytest -q
python -m uvicorn readmit_tieout.main:app --port 8080
```

With Docker: `docker build -t readmission-rate-tieout . && docker run -p 8080:8080 readmission-rate-tieout`

## Technical details

- **Privacy:** the server keeps nothing between requests. Only the browser tab remembers your SQL. Do not paste real patient data into a public demo.
- **Limits:** one SELECT, 4 seconds, 20,000 rows, 20,000 characters. Each query runs in its own process with a memory limit, one at a time, so a runaway query is stopped and the app goes on. File and network access are off. Extracts can be 1 MB together.
- **Shared use:** load repairs are made in temporary tables of one request. Visitors do not see each other's.
- **Data:** about 1,800 encounters from a fixed seed, shaped like a small part of Clarity.
- **Measure:** simplified. A planned return is any elective admission. This is not a certified CMS measure.
- **Fix buttons:** they change known text in the sample SQL. Other SQL is changed by hand.
- **Tests:** ten stays worked out on paper, the four SQL fixes in each order, wrong SQL, runaway queries and parallel visitors.
- **Not included:** sign-in, a Tableau workbook, and connections to Snowflake, Tableau or Epic. You publish the files yourself. The view has been run on DuckDB, not on Snowflake.
