# Incident Hunt Query Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://incident-hunt-query-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Someone leading the response to a break-in works with people who know different tools. This app
traces one invented intrusion with three query languages, drafts the commands for collecting
evidence, and shows which skill on the team roster is missing.

**Live demo: [incident-hunt-query-desk-demo.tanglement.ai](https://incident-hunt-query-desk-demo.tanglement.ai)**

The hosts, people, addresses and logs are invented. Nothing touches a real system.

![The guided hunt with each query and its rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incident-hunt-query-desk/docs/main.webp)

## Try it

1. On **Guided hunt**, press **Run the guided hunt**. Five questions run, from a script started by a document to files sent out. Each shows its query, the rows and what they mean.
2. Open **Query console** and press **Run**. The "Ran as" line shows the SQL that the preloaded KQL query became.
3. Choose SQL in the list, type `DROP TABLE ThreatIntel` and press **Run**. It is refused with "one SELECT statement only".
4. Open **Collection plan** and press **Build plan**. You get an order of collection, three commands and a list of files with the first part of each hash.
5. Open **Team coverage**. One hunt step shows as a gap, because nobody on the roster holds GCIA.

## Screens

| Screen | What it does |
|---|---|
| Guided hunt | Runs five prepared queries and states a prepared verdict |
| Query console | Runs your own KQL, SQL or OSQuery style query on the invented data |
| Collection plan | Writes PowerShell, Velociraptor and CyLR commands for a host name, as text |
| Team coverage | Matches the certification tagged on each step to four invented responders |

## Why it is built this way

- **KQL is translated, not passed through.** The app reads a small subset of KQL, checks filtered column names against the table and binds the values you filter on as parameters. Only `where`, `project`, `summarize count() by`, `sort by` or `order by`, and `take` or `limit` are read, and some malformed queries cause a server error.
- **The SQL box screens what you type.** It refuses comments and a list of write words, and returns at most 200 rows. A query run on its own is stopped when it passes a step budget. Limit: it is not a strict read-only guard, since some SQLite functions can write. The budget counts steps, not seconds. The word check also refuses a harmless query with "update" inside a quoted string.
- **The skill gap is computed, not typed in.** Each hunt step carries one certification, and the app looks for it on the roster. A certificate says nothing about who is free or how good they are.
- **Evidence files have hashes to compare.** The plan shows the start of a SHA-256 for each sample file, and `/api/verify` compares submitted text against it. The page has no button for that, and the same four files are listed for each accepted host name.

![The roster check showing the step that nobody can cover](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incident-hunt-query-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> K[KQL translator]
  A --> G[SELECT guard]
  K --> D[(SQLite in memory)]
  G --> D
  A --> P[Collection plan and roster check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Data | SQLite in memory, filled from a fixed seed |
| Page | One static HTML file with inline script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn huntdesk.api:app --port 8080
```

Then open port 8080 on your machine in a browser.

## Technical details

- **Data:** table names are modelled on Microsoft Sentinel and Defender (`SecurityEvent`, `DeviceProcessEvents`, `DeviceNetworkEvents`), plus `ThreatIntel` and `CollectedArtifacts`. Values are stored as text, so `>` and `<` compare text, not numbers.
- **OSQuery mode:** it offers three views: `processes`, `process_open_sockets` and `logon_sessions`. The database's own catalog can still be read. A table name typed in lowercase still reads the other tables.
- **Commands:** they are text for a person to review. The app sends nothing to any host.
- **Tests:** KQL translation and injection, the SQL screen, the query step budget, the row counts of the prepared hunt, the roster gap, the hash check, the OSQuery table refusal, a bad host name and the health page.
- **Not included:** a detection engine, a real log source, a login or saved queries.
