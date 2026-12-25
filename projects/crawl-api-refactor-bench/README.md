# Crawl API parser refactor bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://crawl-api-refactor-bench-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Beautiful Soup](https://img.shields.io/badge/Beautiful_Soup-4B8BBE)](https://pypi.org/project/beautifulsoup4/)

A service that reads product data out of web pages can spend most of its computing money
parsing the same page over and over. This app runs an old parser and a rewritten one on the
same sample pages, checks their answers and compares what they cost.

**Live demo: [crawl-api-refactor-bench-demo.tanglement.ai](https://crawl-api-refactor-bench-demo.tanglement.ai)**

The catalogue pages and products are invented and generated in code.

![The benchmark table with the old and rewritten parser side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/crawl-api-refactor-bench/docs/main.webp)

## Try it

1. Press **Extract a static page (id 0)**. The reply shows the item count and the first items read from the page's HTML.
2. Press **Extract a script-built page (id 3)**. This page keeps its items in a data block inside the HTML, and the parser reads that block.
3. Press **Run the benchmark (40 pages)** and wait. The table shows pages per second, peak memory, pages that match the known data, and dollars per million pages for both parsers.
4. Read the line under the table: it gives the speed ratio, the cost change and whether the output is identical.

## What it does

It is one page over a small API.

| Part | What it does |
|---|---|
| Call the API | Extracts a page with the rewritten parser and shows the reply |
| Measure the refactor | Runs both parsers over the same pages and tables the results |
| What is real here | Says what is simulated and what the dollar figure assumes |

The API also takes `legacy` or `refactored` as the parser for a single page, and a page count
for the benchmark, held between 10 and 400.

## Why it is built this way

- **The rewrite parses each page once.** It builds one tree from the `div` and `script` tags and their contents and reads the fields from it, where the old parser builds a new tree for each field. The limit: this suits these pages and was not tried on others.
- **Speed counts only next to correctness.** The benchmark compares both outputs with the data the pages were generated from. The limit: the same code makes the pages and the answers, so it says nothing about real sites.
- **Speed is turned into money.** Pages per second becomes dollars per million pages at an assumed $0.0208 an hour. The limit: it times one run of the parsing step with memory tracing on, so figures differ between machines and runs, and benchmarks run at the same moment can spoil the memory peak.
- **Browser rendering sits in one function.** With `SELENIUM_URL` set and the `selenium` extra installed, extracting a script-built page goes to a remote browser. The benchmark does not use the browser. The limit: the sample pages run no script that builds content, and the browser path was not run here.

![A script-built page extracted through the API](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/crawl-api-refactor-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> G[Page generator]
  A -->|static page| P[Legacy or rewritten parser]
  A -->|script page| R[Render step]
  R --> P
  A --> H[Benchmark]
  H --> G
  H --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Parsing | Beautiful Soup with `html.parser` |
| Browser | Selenium, an optional extra |
| Page | One HTML file with its script inline |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. From a clone of the repository:

```bash
cd projects/crawl-api-refactor-bench
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn bench.api:app --app-dir src --port 8080
```

Then open port 8080 on your own machine.

## Technical details

- **Main endpoints:** `GET /` for the page, `/health`, `/api/info`, `/api/page/{page_id}`, `/api/extract/{page_id}` and `/api/bench`.
- **Pages:** generated from the page number as a seed, with 40 items each. Every fourth page is script-built. No outside site is contacted to make them.
- **Input:** on `/api/extract`, an unknown parser name or a page number outside the sample range gets an error reply.
- **Memory:** the peak is what Python's `tracemalloc` reports during the run.
- **Extra files:** they include a `Procfile` and `requirements.txt` beside the container file.
- **Tests:** they cover both parsers on both kinds of page, the benchmark's identical-output flag, and the extract errors.
- **Not included:** real crawling, a database and sign-in.
