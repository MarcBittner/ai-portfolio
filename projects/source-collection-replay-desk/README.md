# Source Collection Replay Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://source-collection-replay-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Anyone who collects data from other people's systems finds that pages get redesigned and numbers change units without notice. This app holds back a batch that fails its checks, proposes a new extractor for a person to approve, and then loads the saved pages.

**Live demo: [source-collection-replay-desk.demo.tanglement.ai](https://source-collection-replay-desk.demo.tanglement.ai)**

The sources and records are invented and built into the app.

![Three sources held after an overnight change, with their quality figures](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/source-collection-replay-desk/docs/main.webp)

## Try it

1. Press **1. The sources change overnight**. Three sources are held. The fourth met a rate limit and an expired token and recovered by itself.
2. Select "Port arrival notices" and press **2. Propose a fix**. You see rejected candidates, the one that passes and the change to the extractor. Press **3. Approve and replay**.
3. Select "Vessel registry changes" and press **2. Propose a fix** again. The page loads and the columns match, but the numbers are 1000 times too small. Approve it.
4. Select "Navigation warnings" and press **2. Propose a fix**. Part of the batch is missing, so no code change is offered. Press **4. Source recovers: backfill**.
5. Press **5. Replay everything again**, then **Run the eval**. The replay adds nothing and the store checksum is unchanged. It reloads only batches loaded with the current extractor.

## What it does

| Part | What it does |
|---|---|
| Sources | Status, completeness, correctness, freshness and extractor version of four sources |
| Checks on the last batch | Each check with its evidence, and the fetch attempts |
| Repair | Diagnosis, the last few candidates tried, the proposed change and sample rows |
| Provenance | Records, with the batch and hash each came from |
| Collection schedule | How often to collect, given change rate, user need and rate limit |
| Eval | Four sources against seven kinds of upstream change, using the rules writer |

The four sources are a web page, a JSON API, an XML feed and a CSV export.

## How the AI is kept honest

- **A model only proposes a column mapping.** It is asked only when a failed batch has every row fetched but changed column names, and its answer must name five different real columns. The mapping then faces the same checks as the rules writer's. The limit: the checks can pass a mapping that is wrong in a way they do not test.
- **A batch that fails a check loads no rows.** The checks cover completeness, parsing, believable dates and agreement with records already held. The limit: up to a fifth of the overlapping records may differ and still pass, and new records are not compared with any held record.
- **A new extractor needs an approval.** The server runs the checks again on the newest held batch before it accepts one. The limit: there is no sign-in, so whoever uses the page is the approver.

![The repair view: rejected candidates and the proposed change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/source-collection-replay-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[pipeline.py: fetch, snapshot, check, load]
  P --> S[sources.py: invented sources]
  P --> Q[(SQLite in memory)]
  A --> R[repair.py: propose extractor]
  R --> L[llm.py] -->|LLM_GATEWAY_URL| M[Model gateway]
  A --> E[evaluate.py]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Store | SQLite in memory, one for each session id the browser keeps |
| Page | One static HTML file |
| AI | A chat completions request to a gateway you configure |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Run these from this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m collector.evaluate
uvicorn collector.api:app --app-dir src --port 8080
```

Open http://localhost:8080. For model proposals, set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` and picks the model. Without it the rules writer proposes alone.

## Technical details

- **Fetching:** a page is tried up to 3 times. An expired token is refreshed and a rate limit is waited out, both simulated. A CAPTCHA wall goes to a person and is not retried. You see that case in the eval.
- **The rules writer:** for renamed columns, it matches by overlap with values already held, then by the shape of the values. Date format and scale are tried until a candidate passes.
- **Data:** each source shows a sliding window of 12 records that gains 4 each cycle, so fetches overlap.
- **Privacy:** the browser keeps a random session id. With a gateway set, column names, a sample value of each and that id go to it.
- **Sessions:** the server keeps 100, and a restart clears them.
- **Eval:** 28 cases. It shows that these planted changes are handled, not how real sources behave.
- **Not included:** network collection, a headless browser, a task queue and durable storage.
