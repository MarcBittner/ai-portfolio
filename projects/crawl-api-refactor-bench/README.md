# Crawl API refactor bench

**Live:** https://crawl-api-refactor-bench-demo.tanglement.ai

Crawled pages feed a Python API, and the parsing code behind it is where the compute bill grows. A common cause is the same page being parsed again for every field.

This app is a small FastAPI service that pulls product data out of crawled catalogue pages with Beautiful Soup. It carries two parsers for the same pages: the legacy shape and the refactored one. A benchmark runs both and shows the speed, memory, correctness and the compute cost per million pages.

## Try it (about three minutes)

1. Press **Extract a static page**. The API returns the items parsed from the page's HTML.
2. Press **Extract a script-built page**. This page keeps its data in a block that a browser would turn into the DOM. The line at the top says whether Selenium or a snapshot did that step.
3. Press **Run the benchmark**. Both parsers run over the same pages. The table shows pages per second, peak memory, how many pages match the known-correct data, and dollars per million pages. The refactor is accepted only if output stays identical.

## Why it is built this way

- **Parse once.** The legacy parser rebuilds the tree for each field; the refactored one parses a restricted tree once and reads all fields from it.
- **Behaviour first, speed second.** Both parsers are checked against the generated truth data, and the benchmark reports whether outputs are identical.
- **Cost in the unit that matters.** Pages per second becomes dollars per million pages on a stated instance price.
- **Rendering is a seam.** Pages that need JavaScript go through `render.py`. With `SELENIUM_URL` set it uses a remote Selenium WebDriver. Otherwise it uses a snapshot and labels that.
- **Deployable on AWS Elastic Beanstalk.** The repo includes `Procfile`, `.ebextensions/` and `requirements.txt`; the container image is the same app.

## Run it locally

```bash
cd projects/crawl-api-refactor-bench
pip install -e ".[dev]"
uvicorn bench.api:app --app-dir src --port 8080
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, Beautiful Soup (`html.parser`), one static page. No database.
- **Endpoints:** `GET /health`, `/api/info`, `/api/page/{id}`, `/api/extract/{id}?parser=legacy|refactored`, `/api/bench?pages=N` (10 to 400).
- **Pages** (`pages.py`): generated and deterministic, 40 items each, every fourth page script-built. No real site is contacted.
- **Cost model** (`bench.py`): `1e6 / pages_per_second / 3600 * 0.0208`, a t3.small on-demand price assumed for the example. Memory is the tracemalloc peak.
- **Limits:** the benchmark measures the parsing step on the host it runs on, so numbers vary by machine; the ratio is the point. Selenium rendering is wired but not run in the hosted demo. The Elastic Beanstalk files are not deployed from this repo.
