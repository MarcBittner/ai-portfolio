# Permit scraper fleet monitor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://permit-scraper-fleet-monitor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A program that copies building permits from county websites breaks when a site changes.
Sometimes it returns nothing. Worse, it sometimes returns rows that look fine and are
wrong. This app catches both, proposes a repair, and waits for a person to accept it.

**Live demo: [permit-scraper-fleet-monitor.demo.tanglement.ai](https://permit-scraper-fleet-monitor.demo.tanglement.ai)**

All permit data is invented and served by the app itself.

![The fleet after the nightly run, with a repair proposed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/permit-scraper-fleet-monitor/docs/main.webp)

## Try it

1. Press **1. Run tonight's scrape**. Five of the eight county sites have changed, and the counters show held rows.
2. With Cedar Flats County selected, press **2. Investigate the selected scraper**. Read the proposed change and sample rows, then press **3. Merge the fix**.
3. Select Mesa Ridge County and investigate. A new "Fee paid" column sits where the job value was, so the old scraper reads fees. The proposal reads the job value instead.
4. Select Lakeview County and investigate. The site asks for a login and a CAPTCHA, and the case is handed to a person.
5. Press **Score the agent**. A table shows each kind of site change against all eight scrapers.

## What it does

| Part | What it does |
|---|---|
| Fleet | Each county scraper, its version and whether it passes |
| Contract | The checks for the selected scraper, with evidence |
| Agent investigation | Diagnosis, candidates tried and the proposed change |
| The county page being scraped | Shows the county's page |
| Merge log | The nightly run and what a person merged or rejected |

## How the AI is kept honest

- **A repair must pass the same checks as the old scraper.** Each candidate is run against the page and the contract. The limit: the contract does not compare address values, and permits new today have no history to compare with.
- **Values are compared with yesterday's run.** A fee read as a job value has a normal shape, but yesterday's permits no longer match. The limit: this needs the two listings to share permits.
- **A person merges.** The server refuses a merge with no proposal, or with one that stops passing. The limit: there is no sign-in.
- **A login wall goes to a person.** A page that loads with "CAPTCHA" or "sign in" on it gets no proposed change. The limit: other wording is not recognised.
- **A model only suggests which column is which.** A mapping that misses a field is discarded. The limit: a mapping that passes the contract can still be wrong in a field the contract checks loosely.

![A candidate repair rejected by the contract](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/permit-scraper-fleet-monitor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[County page] --> P[Scraper spec] --> C{Contract passes?}
  C -- yes --> W[Rows loaded]
  C -- no --> H[Rows held] --> A[Agent diagnoses]
  A -- login wall --> U[Person]
  A --> N[Candidate specs] --> K{Passes contract?}
  K -- yes --> M[Person merges]
  K -- no --> X[Nothing offered]
```

## Stack

| Part | Used |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI and Uvicorn |
| Parsing | BeautifulSoup |
| Page | One static HTML file |
| Data | In memory, no database |
| Model | Optional, through a chat completions gateway |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
PYTHONPATH=src python -m fleet.evaluate
pytest -q
uvicorn fleet.api:app --app-dir src --port 8080
```

Open http://127.0.0.1:8080. Set `LLM_GATEWAY_URL` to let a model suggest a mapping; without it, rules write the candidates.

## Technical details

- **Scraper spec.** A row selector, a selector and format for each field, and a delay between requests. A repair is a new spec, shown as a short diff.
- **Contract.** Fetch status, row count against history, required fields, permit number format, known permit types, dates inside the listing window, median value within three times history, and yesterday's dates and values reading the same.
- **Rate limits.** When a site answers 429, the proposal is a longer delay, not a parser change.
- **Score.** It uses the rules writer only, so it repeats exactly. A repair counts when its rows equal what the site published.
- **Limits.** The sites are bundled stand-ins with labelled cells. Real county systems would need adapters and a scheduler. State is lost on restart, and 300 sessions are kept.
- **Privacy.** With a gateway set, sample values from the page and the session id are sent to it.
