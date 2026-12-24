# Analytics Platform Enablement Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://analytics-platform-enablement-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

Many teams share one data warehouse and the tools around it. Someone has to decide who gets in, watch
the cost, sort out what broke overnight, and see whether people use what is paid for. This desk puts
those four jobs in one place.

**Live demo: [analytics-platform-enablement-desk-demo.tanglement.dev](https://analytics-platform-enablement-desk-demo.tanglement.dev)**

The people, teams, costs and failed jobs are invented.

![Access requests, each checked against the access matrix, with the review list below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/analytics-platform-enablement-desk/docs/main.webp)

## Try it

Visitors share one copy of the data, so press **Reset sample data** first.

1. On **Access requests**, press **Grant** beside **REQ-104**. It is refused, because the access matrix does not list that role for the team.
2. Beside **REQ-102**, choose **Compliance officer** in the list and press **Grant**. The SQL statement appears in the **Change log**.
3. Open **Cost and licenses** and press **Write monthly review note**. It asks the Data Science lead why credits went from 610 to 1490, and lists idle seats to give back before renewal.
4. Open **Overnight failures**. Press **Restart job** on **INC-503**: the runbook says a restart will not fix it. Press it on **INC-501**, and the job is marked as restarted.
5. Open **Adoption report** for a weekly summary for leadership.

## Screens

| Screen | What it does |
|---|---|
| Access requests | Checks each request against the matrix, lists old or unlisted grants, and logs each change |
| Cost and licenses | Credits by team, sudden rises, unused seats, and a note for team leads |
| Overnight failures | Looks for a runbook for each failed job, with buttons to restart, escalate, or draft a runbook where none matches |
| Adoption report | Weekly users, what people search for, and which guides are missing |

## Why it is built this way

- **The access matrix decides, not the button.** The server refuses a role that is not listed for the team, and asks for the named approver where one is needed. Limit: the approver is a name picked from a list. Nobody checks that this person agreed.
- **Old access is looked for as well.** The review lists grants outside the matrix and grants unused for more than 90 days. Limit: the last-used dates come from the sample data. A role that is listed and used, but too broad, is not found.
- **Cost without an owner stays visible.** Credits go to the team in the query tag, then to the owner of the warehouse. The rest is shown as unattributed, 10% in the sample. Limit: a wrong tag is believed.
- **A runbook decides whether a restart is safe.** An error that matches no runbook cannot be restarted, only escalated or drafted. A draft says do not restart and does not count as coverage. Limit: matching is by error text, and the page has no step to approve a draft.
- **Statements are written, not run.** The desk logs the SQL or the admin step, so a person can review it. Limit: it does not know whether someone carried it out. "Restarted" is only a status here.

![Overnight failures with a refused restart and a job restarted by its runbook](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/analytics-platform-enablement-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[core.py: rules and notes]
  C --> Q[queries.sql] --> D[(DuckDB in memory)]
  C --> M{Access matrix}
  C --> R{Runbook}
  M --> L[Change log]
  R --> L
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Page | One static HTML file |
| Database | DuckDB in memory |
| Rules | SQL for the review, the costs and the runbook match; Python for the decisions |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Start in the root of the repository.

```bash
cd projects/analytics-platform-enablement-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn enablement.api:app --port 8080   # then open http://localhost:8080
```

## Technical details

- **Privacy:** there are no accounts. Visitors see each other's changes, and a restart of the server clears them.
- **Limits:** a rise of 25% or more between October and November, after rounding to a whole percent, is marked as a spike for a team. Cost without an owner is marked as needing one instead. A credit is priced at $3.
- **Known gap:** the note on a declined request says that the role is not listed, even when it is.
- **Data:** eight people, 17 matrix rules, nine requests, seven tools and four failed jobs. The date in the sample is 1 December 2026.
- **Tests:** the matrix, the access review, the cost totals, the restart rules and the page.
- **Not included:** links to a real warehouse or its tools, sign-in, and messages to approvers.
