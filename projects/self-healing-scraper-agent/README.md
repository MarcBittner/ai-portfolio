# Self-healing scraper agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://self-healing-scraper-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A scraper can break without noticing: the page changes and the numbers come out wrong. This
app writes the rules that read a page, checks each result against the last good one, and
repairs the rules when the page changes.

**Live demo: [self-healing-scraper-agent.demo.tanglement.ai](https://self-healing-scraper-agent.demo.tanglement.ai)**

The pages, companies and figures are invented and served by the app itself.

![The agent's steps, the repair diff and the extracted rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-healing-scraper-agent/docs/main.webp)

## Try it

1. Press **1. First run: teach it a protected page**. A stand-in bot check turns the plain client away, the agent switches to a browser-like one and writes an extractor.
2. Press **2. Numbers silently change format**. The filing dates switch to European style, and the agent repairs the date format.
3. Press **3. The site is redesigned**. The old rules no longer match, and the repair appears as a difference between two versions.
4. Press **4. Run it again (cached)**. The saved extractor is replayed with no model call.
5. During a run press **Take over**, then **Step** or **Resume**. Press **5. Open the eval** for the offline results.

## Screens

| Screen | What it does |
|---|---|
| Run | Choose a page and layout, watch the steps, see rows, edit the extractor |
| Memory and repair log | The saved extractors and the repairs made |
| Eval | Three pages in four layouts, checked without a model |

## How the AI is kept honest

- **A model proposal must pass the checks.** It is used only if its selectors give readable rows that pass the checks. The limit: a selector that picks a wrong but similar text field can pass.
- **Silent changes are looked for.** Each run checks required fields, row count and large changes in whole numbers and money. The limit: percentages, small wrong changes and text that changes meaning pass.
- **Format faults get a narrow repair.** When the selectors still match, only number and date formats are tried. The limit: if that fails, the run hands over to a person.
- **A failed repair is not saved.** The earlier extractor stays. The limit: saved work lives in memory and is lost on restart.

![The offline eval table and its pass gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-healing-scraper-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Single HTML page] --> A[FastAPI routes]
  A --> S[Agent steps]
  S -->|HTTP| T[Bundled target pages]
  S -->|optional| M[Model gateway]
  S --> V[Validation]
  S --> W[Built-in rule writer]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, uvicorn |
| Parsing | BeautifulSoup with CSS selectors |
| Page | One static HTML file |
| State | In memory, per browser profile |
| Model | An HTTP gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/self-healing-scraper-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m scraper_agent.eval
PORT=8000 PYTHONPATH=src uvicorn scraper_agent.api:app --port 8000
```

Then open http://localhost:8000 in a browser. Without `LLM_GATEWAY_URL` the built-in writer makes the extractors.

## Technical details

- **Checks:** the row count stays within 25 percent of the last good run.
- **First run:** the history starts as the sample's correct rows, which a real site would not give you.
- **Fallback writer:** finds repeating page elements and maps them to fields by header, label or value type.
- **Model use:** asked when no extractor is saved, or the selectors stop matching. After a gateway HTTP error, connection failure or offline reply it is skipped for 120 seconds, unless memory is reset.
- **Limits:** the agent reads only its bundled pages, over plain HTTP with no headless browser. The bot check is a stand-in.
- **Eval limit:** it covers layouts made by the same author and uses the built-in writer only.
- **Not included:** sign-in, scheduling, or a database.
