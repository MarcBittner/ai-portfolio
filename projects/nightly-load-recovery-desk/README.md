# Nightly Load Recovery Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://nightly-load-recovery-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

For the person who runs a company's data platform. The night load broke and the reports refresh
soon. This desk finds the tasks that failed and the green ones whose result is wrong. Then it says
what to rerun, in what order, and which reports to hold.

**Live demo: [nightly-load-recovery-desk-demo.tanglement.dev](https://nightly-load-recovery-desk-demo.tanglement.dev)**

The company, its orders and its distributors are invented.

![Four ways out of a broken night, and what each report shows after them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nightly-load-recovery-desk/docs/screenshot.png)

## Try it

1. Read the first line: 3 tasks are red, 5 more are green and wrong. Press **Run the plan**. It stops at `load_distributor_costs`, because one line of a cost file has a word where the price should be. The daily margin report shows **Held**. The other reports come out right.
2. Press **Set the line aside**. The plan runs again, and each report now matches the source systems.
3. Press **Clear the red tasks**, the usual repair. One distributor's costs load twice, and cost is higher than revenue. **Rerun everything** doubles the shipments too and sends the booking file twice.
4. Set **Time now** to `07:10` and **Tasks at a time** to `1`. The open backlog report cannot make its refresh, so its tasks go last. That lets the margin report arrive on time.
5. Open **Your own night**, change one word in the runbook, such as `writes: append`, and press **Plan this night**.

## What it does

| Part | What it does |
|---|---|
| What each report will show | Runs four ways out on a real database and compares the reports with the source |
| The bad line | One decision about a file, with its consequence |
| The plan | Order, times, reasons and commands for each step, and advice for each report |
| Every task | The scheduler's state next to a verdict on the result |
| Handover note | What broke, what to rerun, who to tell and what the runbook lacks |
| Your own night | Plans your runbook, Airflow run and row counts |

## Why it is built this way

- **Green is not the same as right.** A finished task is questioned when its row count is far from the median of earlier nights, when its input is wrong, or when it started before its input was rerun. Wrong values at a normal row count are not found.
- **A rerun is only advised when the runbook says how the task writes.** Tables that are replaced or merged run again as they are. Tables that append get last night's rows removed first. If the runbook does not say, the chain stops and a person decides.
- **A file that left stays sent.** A task that sends something out is not repeated after it succeeded. The desk tells its owner to agree a correction.
- **Deadlines set the order.** The task with the least time left goes first. If not all reports can make it, the desk tries which ones to give up so that the most readers get theirs on time. It uses usual durations, so a slow night can still miss.
- **The comparison is measured.** Each button builds last night's warehouse in DuckDB, runs the SQL and reads the reports at their refresh times. The clock is simulated, the rows are not.

![The plan with one worker at 07:10, where one report is given up to save another](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nightly-load-recovery-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> I[inputs.py: runbook, run, row counts]
  I --> P[planner.py: verdicts, order, report advice]
  P --> W[warehouse.py: runs the SQL]
  W --> D[(DuckDB in memory, one copy for each run)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Data | DuckDB in memory, PyYAML for the runbook |
| Page | JavaScript modules and CSS, without a build step |
| Tests | pytest, with the SQL run in DuckDB |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/nightly-load-recovery-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn loaddesk.main:app --port 8080
```

## Technical details

- **Privacy:** the server keeps no state. What you paste is planned and dropped. The browser remembers your choices on the sample, and **Reset sample data** clears them.
- **Input:** the runbook is YAML. The run is the JSON that Airflow returns for the task instances of one run. Row counts are CSV with the columns `task,run_date,rows`.
- **Volume rule:** below 70% or above 150% of the median counts as wrong, from four earlier nights on. A person can accept a count with **This count is right**.
- **Limits:** 120 tasks and 400,000 characters for each text. Two sample runs at a time, others wait.
- **Tests:** `tests/test_planner.py` holds schedules worked out by hand. `tests/test_warehouse.py` compares each way out with sums from the source tables.
- **Commands:** the plan writes `airflow tasks clear` lines and delete statements for you to read. The desk does not run them against your systems.
- **Not included:** a connection to a scheduler, warehouse or connector service, alerts, access rights and sign-in.
