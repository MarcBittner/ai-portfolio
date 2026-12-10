# Source collection replay desk

**Live:** https://source-collection-replay-desk.demo.tanglement.ai

Collecting data from other people's systems fails in ways you do not control. A web page is redesigned. An API starts sending numbers in thousands without saying so. A feed returns half a page. A platform rate limits you and expires your token in the same night.

This app collects from four such sources. A batch that fails a check is held whole, with the raw pages saved. An agent proposes a new extractor, the checks judge it, a person approves it, and the held pages are replayed so nothing is lost and nothing is written twice. All sources and records are invented and bundled with the app.

![Sources held after an overnight change, with a proposed repair](docs/screenshot.png)

## Try it (about three minutes)

1. Press **1. The sources change overnight**. Three sources are held. The fourth hit a rate limit and an expired token and recovered by itself; select it to read the attempts.
2. With **Port arrival notices** selected, press **2. Propose a fix**. Columns were renamed and dates flipped. Read the rejected candidates and the one that passes, then press **3. Approve and replay**.
3. Select **Vessel registry changes** and press 2 again. Nothing looks broken, but every number is 1000 times too small. It was caught because records already held no longer read the same. Approve it.
4. Select **Navigation warnings**. Its second page returns 503, so no code change is proposed. Press **4. Source recovers: backfill**.
5. Press **5. Replay everything again**: every record is recognised and the store checksum does not change.
6. Press **Run the eval** for all four sources against all seven kinds of upstream change.

## Why it is built this way

- **Hold the batch, keep the raw pages.** A half-loaded batch is harder to repair than a missing one. With the raw pages saved, a parser fixed tomorrow still applies to today's data.
- **"200 OK" is not success.** Each batch is checked for completeness, schema, believable dates, and agreement with records already held. The last one catches the quiet unit change.
- **The model proposes, code decides.** A model may map renamed columns. Its mapping is used only if it passes the same checks as the rules writer's, and the page says which one answered.
- **Replay must be safe.** Records are keyed by source and record id and compared by content hash, so retries, overlaps and replays cannot create duplicates.
- **Not everything is a code problem.** Rate limits and expired tokens are retried, an outage waits for a backfill, and a CAPTCHA goes to a person. It is never bypassed.
- **Collect as often as it is worth.** The schedule comes from how often a source changes, how soon its users need the data, and what its rate limit allows.

## Run it locally

```bash
cd projects/source-collection-replay-desk
pip install -e ".[dev]"
uvicorn collector.api:app --app-dir src --port 8080   # http://127.0.0.1:8080
PYTHONPATH=src python -m collector.evaluate           # offline eval, exit 1 on a regression
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to let a model propose column mappings. Without it the rules writer proposes.

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite in memory (one store per browser session, 100 kept), one static page.
- **Sources** (`sources.py`): HTML table, JSON, XML and CSV, each a sliding window of 12 records that gains 4 per cycle, so consecutive fetches overlap.
- **Pipeline** (`pipeline.py`): fetch with up to three attempts per page, snapshot (raw pages, SHA-256, expected count), extract, check, load. Loading is an upsert on `(source, key)`; an unchanged content hash counts as a duplicate. Approval adds a new extractor version and replays held snapshots oldest first, re-running the checks on each.
- **Quality measures:** completeness against what the source currently publishes, correctness against the same, age of the last good load against the users' need, duplicates absorbed, and the share of records traceable to a snapshot and extractor version. Completeness and correctness can be exact here only because the sources are simulated.
- **Repair** (`repair.py`): the rules writer matches columns by overlap with values already held, then by value shape; date format and scale are searched, and every candidate runs through the checks.
- **Eval** (`evaluate.py`): 28 cases, rules writer only. A case passes if it is handled as expected, no wrong row reaches the store, and (unless escalated) the store ends up equal to everything the source published.
- **Limits:** sources are bundled stand-ins, with no real network collection or headless browser. The agreement check assumes consecutive fetches overlap and that real revisions are rare. A production version would put snapshots in object storage and run sources on a task queue.
- **Deploy contract:** `GET /health`, `$PORT`, `oracle.conf` (256 MB, 0.5 CPU).
