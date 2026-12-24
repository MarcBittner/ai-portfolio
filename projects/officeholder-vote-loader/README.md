# Officeholder Vote Loader

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://officeholder-vote-loader-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

An advocacy team wants to publish how each state representative voted on climate bills. The
bill feeds spell names differently and disagree on a vote, and one still lists someone who has
left office. This page loads the feeds, holds what is wrong, and publishes when five checks pass.

**Live demo: [officeholder-vote-loader-demo.tanglement.dev](https://officeholder-vote-loader-demo.tanglement.dev)**

All people, bills and election results are invented.

![The five checks after a load, with the problems each one holds](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/officeholder-vote-loader/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Load new feeds**. The banner says 5 of 5 checks fail, and **Publish voting records** stays grey.
2. Under **Every vote belongs to a known officeholder**, press the first **Link name**. Two spellings of the same short name are settled at once, and the check turns to **PASS**.
3. Press **Drop this vote**, then the button that starts with **Use feed A**, then **Add officeholder**. The banner now says the load is ready to publish.
4. Press **Publish voting records**. A table lists each vote, followed by **What this table does not say**.
5. Press **Load new feeds** again. A new bill brings 7 new rows, the short name matches by itself, and the load waits to be published again.

## What it does

| Part | What it does |
|---|---|
| Load new feeds | The first press reads two bill feeds and the county results. Later presses read one newer bill |
| Every vote belongs to a known officeholder | Lists names that match nobody on file, and lets a person link them |
| Every vote was cast during the person's term | Finds votes dated outside a term, which can be dropped |
| The two feeds record the same vote | Shows both versions, and a person picks one |
| Counted votes equal the official totals | Compares the yes and no counts for each bill |
| Every election winner has an officeholder record | Adds up precinct rows and finds winners who are missing |
| Publish voting records | Shows the table, with notes on blanks, dropped rows and settled votes |

## Why it is built this way

- **An unclear name waits for a person.** A name matches only within its district, after case, accents, suffixes, initials and five common nicknames are evened out. A surname written first is turned round only if a comma follows it. The limits: "Tran, Bob" matches Robert Tran, but "Tran Robert" does not. A father and son with one name and one district would look the same, because "Jr." and "Sr." are both removed.
- **A person's answer is kept as data.** A link is stored by district and simplified name, so later loads reuse it. The limit: initials are not part of that name, so another person in the district with the same surname and only initials would match too.
- **Publishing is blocked on the server.** The publish call runs the five checks again and refuses if one fails. The limit: if both feeds hold the same two swapped votes, the totals still add up and the checks pass.
- **Loading twice adds no duplicates.** A row with the same source, bill, district and name is skipped. The limit: a corrected vote sent under the same name is skipped as well.

![The published table, with the notes on what it does not say](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/officeholder-vote-loader/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> F[FastAPI routes]
  F --> S[Store: load, match, checks]
  X[Two sample bill feeds and precinct rows] --> S
  S --> N[Name matching]
  S --> D[(SQLite tables and views)]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11 or newer, FastAPI, Uvicorn |
| Data | SQLite through the Python standard library, with SQL views for votes and winners |
| Page | One HTML file with its script inside |
| Tests | pytest, with ruff for style |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/officeholder-vote-loader
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn voteloader.api:app   # http://localhost:8000
```

## Technical details

- **Checks:** each check is one SQL query in `store.py`. The page shows it under **SQL for this check**.
- **Data:** `sample.py` holds eight officeholders, three bills and the precinct rows. The feeds are small nested records in two different shapes.
- **Storage:** the database file is rebuilt when the server starts. Visitors share it, and **Reset sample data** clears it for everyone.
- **API:** the routes are listed at `/docs`.
- **Tests:** they cover name matching, each held problem, the publish block, reuse of a saved link and refused actions.
- **Limits:** one chamber, no sign-in, no schedule and no connection to a real bill service. The page does not record who settled a problem.
