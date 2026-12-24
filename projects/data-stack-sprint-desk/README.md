# Data stack sprint desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-stack-sprint-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small data team pays for tables nobody reads, while a report people trust goes out of date. This
desk is for the lead of that team. It proposes what to stop, slow and repair in the next sprint. It
checks who reads each table, what the bill does, and whether the right people have the hours.

**Live demo: [data-stack-sprint-desk-demo.tanglement.dev](https://data-stack-sprint-desk-demo.tanglement.dev)**

The data is invented.

![The sprint: what to stop, slow and fix, with the usual estimate beside the replayed bill](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-stack-sprint-desk/docs/screenshot.png)

## Try it

1. Read **This sprint**. The job that failed 44 times is stopped: nobody reads it. The one that failed 3 times is repaired: it made the Revenue dashboard late.
2. Press **Take out** beside *Stop mart_campaign_attribution*. The saving of *Load HubSpot every 2 h* changes too, because they share a warehouse. Press **Undo my picks**.
3. Under **Looks unused, is not**, press **Stop anyway** on *SUPPORT_ASSISTANT_SVC reading fct_ticket_answers*. The page names the reader that breaks and locks the change set. The hours this takes push out the revenue repair. Press **Put everything back**.
4. Under **Ask before you decide**, press **Not needed**. The five tables behind that dashboard join the sprint and other work moves out.
5. Press **Savings first**. The bill falls further, and the Revenue dashboard stays late. Then press **Write the change set**.

## What it does

| Part | What it does |
|---|---|
| This sprint | Work that fits the hours, with evidence, savings and who does it |
| Ask before you decide | Declared dashboards that nobody opened. The owner's answer changes the plan |
| Looks unused, is not | Services missing from dbt, and readers who come once a quarter |
| Not this sprint | What was left out and why. **Put in** forces an item to the front |
| Who has the hours | Free hours you can edit |
| When the warehouses are on | One day, now and after |
| Hand it over | A change set and a note for the business |
| Use your own exports | Replace the six files, or edit `team.yaml` |

## Why it is built this way

- **A saving is a replay, not a share.** A warehouse bills while it is on. The desk removes or slows the jobs in a week of queries and bills the week again. It compares each combination of the 12 largest savings, because two jobs can save nothing alone and a lot together. Start times stay as they were.
- **Unused means unused by everyone downstream.** A table stops only if nobody was seen reading it or anything built from it. Three evenly spaced bursts of reading count as a seasonal reader. A reader who comes once a year needs a longer reads file.
- **Failures count by hours late, not by number.** Each reader has a freshness promise, 24 h if none is written. A load is slowed only as far as the promise and the build after it leave room.
- **Hours belong to people.** Work goes to someone who knows the system, or to that person and a learner: half the hours for one, all of them for the other. You enter the estimates.
- **The model only words the note.** Code rejects a text with a figure that is not in the plan or a missing name. It does not judge meaning. The page says whether a model or the fixed template wrote it.

![Stopping a table that a service still reads, with its lineage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-stack-sprint-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: files and choices] --> A[FastAPI]
  A --> I[Read and check six files]
  I --> L[Lineage and readers]
  L --> P[Plan: savings, repairs, hours]
  R[Bill replay in NumPy] --> P
  P --> B
  P --> C[Change set]
  P --> N[Note] -.-> M[Optional language model]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Rules | NumPy for the bill replay, plain Python for lineage and planning |
| Screen | HTML, CSS and JavaScript without a framework |
| Inputs | dbt manifest, Snowflake and connector exports as CSV, YAML for the team |
| Tests | pytest, and dbt with DuckDB to parse the change set |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn stackdesk.main:app --port 8080
```

Or `docker build -t data-stack-sprint-desk . && docker run -p 8080:8080 data-stack-sprint-desk`.

## Technical details

- **Privacy:** files stay in the browser tab and go to the server with each request, which keeps none. SQL text is removed first.
- **Model:** set `LLM_GATEWAY_URL` to an address that speaks the OpenAI chat format. The request has no key and no model name, so the gateway must choose.
- **Data:** `dbt parse` writes the sample manifest from `sample_dbt`. The queries come from a fixed seed.
- **Tests:** billing is checked by hand-worked cases and a second-by-second clock. dbt parses the sample project with the change set applied, and refuses a cut the rules would prevent.
- **Limits:** 8 MB of files. Multi-cluster warehouses, storage and serverless costs are not counted.
- **Not included:** sign-in, a live Snowflake connection, or running the changes. The Snowflake SQL has not been run against a live account.
