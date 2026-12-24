# Research Index Cost Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://research-index-cost-planner-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

People who search papers and patents want the best matches, and also want filters such as year and
type to hold. This app runs the same question in three ways, and shows what each one finds,
how long it takes and what it would cost.

**Live demo: [research-index-cost-planner-demo.tanglement.ai](https://research-index-cost-planner-demo.tanglement.ai)**

All papers, patents and organisations are invented. The prices are a model, not a bill.

![A filtered search with the chosen way and its cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-index-cost-planner/docs/main.webp)

## Try it

1. Press **1 · Filtered search: planner picks**. Eight patents appear. Above them the page says which way it chose, why, and the modeled cost for a million such searches.
2. Press **2 · Compare all three strategies**. Filtering first finds eight records. Ranking first and filtering after finds one of those eight. The plain database read finds seven and costs about four times as much.
3. Press **3 · Load a batch with bad records**. Three of six records are accepted, and three are set aside with the reason. Press it again: the three good ones count as updates.
4. Press **4 · Take the search index down**. The same search still answers, marked "Degraded answer", and a critical alert appears under **Operations** with what to do.
5. Press **5 · Bring it back**. The search uses the index again and the critical alert goes away.

## What it does

| Part | What it does |
|---|---|
| Search | Takes words, type, year and organisation, and shows results with the work done |
| Compare strategies | Runs the three ways side by side, with time, cost and share of the best results found |
| Ingestion | Checks a batch of records, adds or updates the good ones and sets the bad ones aside |
| Operations | Shows alerts, what to do about them, and how fast each part of the app answers |

## Why it is built this way

- **Filters are applied before ranking.** Ranking first looks at a short list of top matches, and the filter can then remove most of it. Filtering first avoids that. It costs a read of the matching record numbers, which grows when the filter is loose.
- **The page says why it chose a way.** The rule is simple: with search words it filters first and ranks, without them it reads the database. It does not compare costs before it picks, so the comparison button is there to check the choice.
- **A search outage gives a weaker answer.** The database answers instead and the page says so. It needs all the words to be present and sorts by citations, so the list can be shorter and in another order. **Compare strategies** still shows "search index is not answering" in two of its three rows.
- **Sending a batch twice does not make copies.** A record with a known number is updated. This depends on the sender keeping the numbers stable, and the bad records are listed again each time.
- **Cost is counted from the work done.** Rows and index entries read are multiplied by fixed prices in the code. That makes the three ways comparable, but it does not predict a real bill.

![The three ways side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-index-cost-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Planner]
  P -->|no words, or index down| D[(SQLite in memory)]
  P -->|words| I[Word index in memory]
  I -->|filter| D
  R[Record batch] --> V[Checks] --> D
  V --> I
  V --> Q[Set aside]
  A --> O[Alerts and timings]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Page | One static HTML file |
| Data | SQLite in memory |
| Search | A BM25 word index written in Python |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. No keys and no search server.

```bash
pip install -e ".[dev]"
uvicorn rdplan.api:app --port 8080
```

Open port 8080 on your machine. Run the tests with `pytest -q`.

## Technical details

- **Data:** 6,000 records from a fixed starting number, so each start gives the same set.
- **Prices:** a row read counts 1 unit, an index entry 0.1 a fetched record 1, and a matching number passed to the index 0.02. A million units cost $0.40 in the model.
- **Alerts:** they cover an index outage, a 95th percentile above 150 ms for one address after five requests, a high error rate, records set aside, and weaker answers served. They show on the page and are not sent to anyone.
- **Privacy:** there is no login. Records, counters and the outage switch are shared by visitors, so another visitor can take the index down while you look.
- **Limits:** a search returns up to 50 records and a batch holds up to 2,000. Both the records and the counters are lost at a restart.
- **Tests:** 18 tests cover the checks on records, the three ways, the outage, the alerts and the web calls. They pass.
- **Not included:** a real search server, meaning-based search, user accounts and lasting storage.
