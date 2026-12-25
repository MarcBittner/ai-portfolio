# Unlicensed-use intake desk

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A music rights team has to find adverts that use a song without a licence, across sources
that fail, repeat themselves and change their format. This app simulates that intake, shows
what was lost or repeated, and opens a case for each unlicensed advert it finds.

This one has no live address; it runs on your own machine. The posts, tracks, sources and prices are invented.

![Source health after the scripted faults](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/third-chair-demo/docs/main.webp)

## Try it

1. Press **Arm scripted faults**, then **Run to end**. The counters show repeats, retries and 40 records set aside.
2. Under the dead-letter list, press **Propose + verify mapping, replay** adshelf. The 40 records are read again.
3. Open **3 · Cases & reconciliation** and press **Repair all gaps**. The missing posts are fetched by id.
4. Select a case and press **Advance to** Enforce, then License.
5. Open **2 · Match queue** and tick **unlicensed ads only**.

## Screens

| Screen | What it does |
|---|---|
| 1 · Source health | Limits, retries, cost and counts per source, dead letters, event log and fault buttons |
| 2 · Match queue | Up to 80 posts with the matched track, advert or user content, and why |
| 3 · Cases & reconciliation | Case stages, gaps per source and day, and a build or buy cost table |

## Why it is built this way

- **A repeated delivery is not stored twice.** Each post is keyed on its source and id, and the repeat is counted. The limit: the same clip under a new id counts as new.
- **A failing source keeps its place.** The read position does not move during errors, and three outage failures in a row pause the source. The limit: late posts are not caught this way, so the app compares counts afterwards.
- **A new field name is checked before use.** A proposed mapping is applied only if the set-aside records then parse with text in the id, account, caption and audio fields. The limit: the time field and the meaning are not checked.
- **Rules decide what is an advert.** Weighted signals give the score and no model is used. The limit: an advert with no signals passes as user content.
- **A licence for the track stops a case.** A case needs a matched track, an advert and an account with no licence for that track. The limit: the licence list is invented.

![Cases and the reconciliation table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/third-chair-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[Three simulated sources] --> I[Intake and mapping]
  A --> I
  I --> D[SQLite in memory]
  I --> X[Dead-letter list]
  D --> M[Match and classify rules]
  M --> C[Cases]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, one static page |
| Data | SQLite in memory |
| Matching | Hand written rules in Python |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/third-chair-demo
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn third_chair.api:app --port 8080
```

Open http://127.0.0.1:8080.

## Technical details

- **Data.** 400 posts and 60 tracks from a fixed seed, so **Reset** gives the same starting run.
- **Matching.** It tries the exact title, the title without edit tags, overlap of words, then the title named in the caption. There is no audio analysis.
- **Faults.** A rate limit storm, an outage, a field rename, a repeated page and a page that arrives short.
- **Costs.** The table projects invented prices to 30 million posts a month, using the requests per page measured in the run.
- **Privacy.** Nothing is scraped and no visitor data is kept.
- **Not included.** Real platforms, real licences, legal notices, sign-in and saved state.
