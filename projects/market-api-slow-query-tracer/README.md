# Market data API slow query tracer

![A slow request traced to the query behind it](docs/screenshot.png)

A latency SLO monitor for a market data API. When requests for trade history get slow, it answers three questions: is this worth waking someone for, which query (or what else) made the request slow, and does the proposed fix really work?

**Live:** https://market-api-slow-query-tracer.demo.tanglement.ai · all trades and symbols are invented.

## Try it (about three minutes)

1. The page opens on **A release drops an index**. The error budget is burning fast enough to page. The slowest request is traced to one statement, and its query plan reads the whole table.
2. Press **Add an index on trades**. The fix runs on a copy of the database: same rows, far less work, request back under 250 ms. Type a name and approve it.
3. Press **One query per symbol**. No single query is slow. The same lookup simply runs 80 times. Adding an index is rejected; batching passes.
4. Press **The query is fine, Python is not**. A profile shows the time going into building the response. Pages of 500 rows pass.
5. Press **Slow below the application** (the database is not the problem) and **A three-minute blip** (nobody is paged).
6. Press **Run the eval**, then **Show the alert rules**.

## Why it is built this way

- **Page on error budget burn.** A one-hour and a five-minute window have to agree, so a short spike stays quiet.
- **Follow the time, then name the statement.** "The database is slow" is not something anyone can fix. A statement, its plan and how often it ran is.
- **Try the fix before believing it.** A fix passes only if the answer is identical and the slow request gets back inside the target. The other three fixes are rejected for the same incident.
- **Code decides, a model comments.** The optional model reads the same trace. If it disagrees with the span timings, the page says so and ignores it.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
uvicorn slowtrace.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page. No external services are required.
- `db.py` builds an in-memory SQLite database (96 instruments, 96,000 trades). Rows, `EXPLAIN QUERY PLAN` output and VM step counts come from SQLite itself. Latency is a fixed cost per step, row and round trip, so results repeat exactly; it is not a benchmark.
- `api_under_test.py` is the endpoint being watched and emits spans. `slo.py` holds the SLO (99% under 250 ms), the multiwindow burn rate and a Prometheus alert rule. `attribute.py` reads only the slow traces. `trial.py` applies each fix to a copy of the data and compares the answers.
- The encoding profile is a live `cProfile` run. The network evidence (`ss` output) is simulated text.
- `python -m slowtrace.evaluate` replays five injected faults ten times each with different symbols and time ranges. Because the faults are injected, this checks that the rules tell them apart, not how they do on unseen faults.
- The model is reached through an OpenAI-style gateway set by `LLM_GATEWAY_URL`. Without it everything else works and the page says no model answered.
