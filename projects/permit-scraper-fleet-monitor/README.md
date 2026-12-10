# Permit scraper fleet monitor

**Live:** https://permit-scraper-fleet-monitor.demo.tanglement.ai

A scraper fleet that pulls building permits from county sites breaks in two ways. The loud way is a scraper that returns nothing. The quiet way is worse: the page still loads, the scraper still returns rows, and the numbers are wrong.

This app runs eight county scrapers, each with a contract test. When a site changes, an agent investigates and proposes a fix. The contract decides whether the fix is good enough to show, and a person decides whether to merge it. Rows from a failing scraper are held back from the warehouse until then. All counties and permits are invented and bundled with the app.

![Fleet view with an agent investigation](docs/screenshot.png)

## Try it (about two minutes)

1. Press **Run tonight's scrape**. Five of the eight sites have changed. The counters show how many wrong rows a monitor that only checks "HTTP 200 and some rows" would have loaded.
2. **Cedar Flats** was redesigned. Press **Investigate**, read the diff and the sample rows, then **Merge**.
3. **Mesa Ridge** added a "Fee paid" column where the job value used to be, so the old scraper now loads fees as job values. It looks plausible, and the contract rejects it because permits seen yesterday no longer match. Any repair candidate that picks the fee is rejected the same way.
4. **Harbor** switched to day/month dates. **Pine Hollow** started rate limiting, so the fix is to the fetch, not the parser.
5. **Lakeview** now asks for a login and a CAPTCHA. The agent proposes nothing and hands it to a person.
6. Press **Score the agent** for all eight scrapers against all six kinds of change.

## Why it is built this way

- **Generation is cheap, verification is the job.** A model or a rule may write any selector it likes. It is only offered for merge if it passes the same contract as the scraper it replaces.
- **Check values against history.** Shape checks pass on a fee read as a job value. Re-reading yesterday's permits and comparing does not.
- **A person owns the merge.** The server refuses to merge anything that was not proposed or no longer passes.
- **Some failures are not code.** A CAPTCHA is escalated, never worked around.

## Run it locally

```bash
cd projects/permit-scraper-fleet-monitor
pip install -e ".[dev]"
uvicorn fleet.api:app --app-dir src --port 8080   # http://127.0.0.1:8080
PYTHONPATH=src python -m fleet.evaluate           # offline score, exit 1 on a regression
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, BeautifulSoup, one static page. State is in memory, one fleet per browser session (300 kept).
- **Scraper spec** (`scrape.py`): a row selector, a selector and format per field, and a fetch delay. A repair is a new spec, so every change is a short, readable diff.
- **Contract:** fetch status, row count against history, required fields, permit number format, known permit types, issue dates inside the listing window, median valuation within 3x of history, and permits seen yesterday reading the same today.
- **Agent** (`agent.py`): classifies the failure (rate limit, login wall, redesign, wrong values). For parser failures it asks a model to map column labels to fields when `LLM_GATEWAY_URL` is set, adds every mapping the rules writer can derive, and runs each candidate through the contract until one passes. A model answer that is not a complete mapping onto real columns is discarded, and the page says so.
- **Score** (`evaluate.py`): rules writer only, so it reproduces exactly. A repair counts only if its rows equal what the portal published.
- **Limits:** the portals are bundled stand-ins with labelled cells; real county systems need per-vendor adapters, a headless browser for some, and a run scheduler. The anchor check assumes listings overlap from one day to the next.
- **Deploy contract:** `GET /health`, `$PORT`, `oracle.conf` (256 MB, 0.5 CPU).
