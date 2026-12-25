# Which days of ad lead numbers are out of date

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ad-insights-lead-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A marketing team buys leads with ads. Leads keep arriving for days after the click, so the ad platform
rewrites past days, and a warehouse that loads only yesterday reports too few leads and too high a cost.
This daily load shows the gap, closes it and ranks ad sets by what a qualified lead costs.

**Live demo: [ad-insights-lead-pipeline-demo.tanglement.dev](https://ad-insights-lead-pipeline-demo.tanglement.dev)**

All ads, leads and amounts are invented, and the ads platform is a stand-in written in code.

![Lead counts, data checks and cost per qualified lead](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-insights-lead-pipeline/docs/main.webp)

## Try it

1. Open the page. The **Matches Meta today** check fails with 428 leads missing, and cost per lead reads $33.41 in the warehouse against a true $20.23.
2. Set **Reload window** to **Last 7 days**. The check passes and both cost tiles read the same.
3. Read the ad set table. The ad set with the cheapest leads ranks 4 of 4 on cost per qualified lead.
4. Set **Reload window** back to **Yesterday only**, tick **API renames a field** and press **Run next day's load**. Eight rows are set aside, and **Schema contract** and **Freshness** fail.
5. Untick that box and tick **API rate limit**. The load log lists each wait and retry, and the day loads. **Start over** resets the controls.

## What it does

| Part | What it does |
|---|---|
| Reload window | Sets how many days are loaded again, beside the next day button and three faults: rate limit, renamed field, pixel fires twice |
| Lead tiles | Run date, then leads and cost per lead in the warehouse and in the source today |
| Data checks | Schema contract, freshness, match with the source, pixel and server dedup |
| Ad set table | Spend, leads, cost per lead and its rank, qualified leads, cost per qualified lead, return on spend, click rate, cost per click and the SQL |
| Click date table | Each day's spend, warehouse count, source count, gap and last load date |

## Why it is built this way

- **Past days are loaded again.** The load pulls a trailing window and upserts on date and ad, so a restated day is corrected in place. The limit: lag longer than the window stays stale. Seven days is enough here because the sample leads arrive within six days of the click.
- **A row without an expected field is set aside.** It is counted and not guessed at, and the check reports what the last such row lacked. The limit: only the listed top-level fields are checked. Other bad values can stop the load or be stored as they are.
- **A conversion is counted once.** The browser pixel and the server send the same event id, and conversions are counted by distinct id. The limit: this relies on the two sharing that id, and the lead tiles use the ad platform's own counts.
- **Spend is summed before it meets lead quality.** The SQL totals spend per ad set first, so joining the sales records cannot multiply it. The limit: the join is on ad set name, so two campaigns reusing a name would mix.

![The renamed field fault failing the schema and freshness checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-insights-lead-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Stand-in ads API] --> L[Daily load: fetch, check, upsert]
  P[Pixel and server events] --> W[(SQLite warehouse)]
  C[Sales records] --> W
  L --> W
  W --> R[Checks and SQL mart] --> B[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| Load and API | Python, FastAPI, Uvicorn |
| Warehouse | SQLite, built in memory, with the schema and mart in SQL files |
| Page | One static HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder, then open http://localhost:8080.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn adpipe.api:app --port 8080
```

## Technical details

- **Replay:** each new set of controls rebuilds the warehouse from the first run, so the chosen window applies to the whole history. The faults on rate limit and field name hit only the latest run.
- **Retries:** a rate limit waits as long as the source asks and a server error backs off, for up to 5 attempts per page. The waits are counted, not slept.
- **Qualified lead:** a sales score of 60 or more. Return on spend uses an assigned value per qualified lead, not booked revenue.
- **Privacy:** there is no sign-in, no database keeps what a visitor does, and results depend only on the controls. Recent results are cached in memory.
- **Tests:** they cover paging, retries, giving up, the reload window, upserts, the contract, dedup and the API.
- **Not included:** a real ad platform connection, a scheduler or orchestrator, a cloud warehouse.
