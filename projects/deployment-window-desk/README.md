# Deployment Window Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://deployment-window-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)

The person who installs a release at night has one window, a script that cannot be taken back, and
many places to misread a value. This page compares tonight's papers before the start, runs the
steps in order, and when one fails says whether to try again, escalate or roll back while there is time.

**Live demo: [deployment-window-desk-demo.tanglement.dev](https://deployment-window-desk-demo.tanglement.dev)**

The mortgage lender, its loans, its servers and its change ticket are invented.

![The checks before the start, with a wrong database name in the tenant variables](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deployment-window-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Two checks block the start. The production variable names the UAT database, and the script drops a column in which 12 rows hold a value.
2. Press **Take the name from the ticket** and **The DBA agreed in the ticket**. Then press **Open the window and run**. At 21:30 the database script fails on two loans with one number. Five of seven batches are already in the database.
3. Read the advice, then press **Escalate to** DBA. The answer comes at 21:50, before the last time to roll back at 22:07.
4. Press **Go on from batch** 6. The rest runs, the checks pass, and the night ends at 22:28. The advice warned you: after 22:07 a new failure could not be undone inside the window.
5. Press **Start the night again**. Pick **A report holds a lock on the rate locks** under "What goes wrong tonight" and run it. This time the advice is **Run the step again**, because nothing was changed.

## What it does

| Part | What it does |
|---|---|
| Settle this before you start | Compares ticket, tenant variables, deploy report and both scripts, and says who settles each problem |
| The window | Time used, steps left, and the last minute to roll back |
| The runbook | Nine steps in a fixed order, with the point after which only a restore helps |
| Failed step | The error, what is already changed, the advice, and when each choice would end |
| Read a log | Finds the first cause in your own log, names the team and takes out credentials |
| Tonight's papers | Paste your own ticket, variables, report and scripts |

## Why it is built this way

- **The script really runs.** Each night gets its own small database, and the T-SQL batches are run in it one by one. The error, the half-changed state and the restore are read from that database. Limit: SQLite stands in for SQL Server and runs only table, column, index and data changes.
- **A drop is judged by the rows it would lose.** The deploy report warns about two columns. The page counts the values in each: one column is empty, the other blocks the start. Limit: it counts in the sample customer's database, not in yours.
- **The clock is part of the advice.** The last time to roll back is the end of the window less four things: the restore, the comparison, the start of the old version and the word to the customer. If a team would answer later than that, the advice changes to **Roll back**. Limit: the minutes are planned values.
- **Trying again is the exception.** One retry is advised when a lock or a deadlock was the cause and nothing was changed. Limit: the list of known errors in `logs.py` is short, and an unknown one is escalated.

![The failed database script, the advice and the time each choice would end](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deployment-window-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: papers and list of actions] --> A[FastAPI]
  A --> C[checks.py: compare the papers] --> B
  A --> N[night.py: replay the night]
  N --> Q[sql.py: run T-SQL batches] --> D[(SQLite, one per request)]
  N --> L[logs.py: cause, team, credentials]
  N --> B
```

## Stack

| Layer | Choice |
|---|---|
| Checks, replay and API | Python 3.11, FastAPI, Pydantic |
| Customer database | SQLite, built new for each request |
| Papers | Octopus tenant variables (JSON), DACPAC deploy report (XML), T-SQL |
| Screen | JavaScript, HTML and CSS, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11.

```bash
cd projects/deployment-window-desk
pip install -e ".[dev]"
pytest -q
uvicorn windowdesk.main:app --port 8080
```

## Technical details

- **State:** the browser keeps the papers and the list of actions. The server replays them and stores nothing, so a restart loses nothing.
- **Stand-ins:** the queue, the containers, the Citrix servers, the customer's reply and the teams' answers are played by the app, and the log marks them.
- **Your own script** runs with file access, PRAGMA and extensions off, a size limit, 0.4 seconds a statement and 3 seconds a night. A statement that SQLite cannot run blocks the start. An error the sample does not know gets a plain "roll back" from the team.
- **Credentials:** passwords, keys and tokens are cut from logs, messages and the ticket text by patterns. Look once more yourself before you share a log.
- **Tests:** the times and the failed batch were worked out by hand from the minutes and the script.
- **Not included:** sign-in, and connections to SQL Server, Octopus Deploy, Citrix or a ticket system.
