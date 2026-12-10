# Polite crawl quality board

**Live:** https://polite-crawl-quality-board.demo.tanglement.ai

Collecting data from the web goes wrong in two ways. The crawler pushes too hard and gets blocked. Or it keeps running, a site quietly changes, and half-empty records reach customers.

This app crawls eight simulated company directories, each misbehaving in one way, and shows how pacing, backpressure, retries and a release gate deal with them. When a fetch fails, a model names the cause from the wire trace, and its answer counts only if the trace backs it up.

![Release gate and host table after a crawl](docs/screenshot.png)

## Try it (about three minutes)

1. Press **1. Run the polite crawl**. Five sources pass the release gate. Three are held: a hostname that no longer resolves, a login that expired, and a redesign that returns 200 with a field missing.
2. Under **Failures**, press **Diagnose** on the dead hostname or the expired login. The page says whether the model or the rules decided.
3. Press **2. Run it without pacing**. The rate-limited site bans the crawler and the writer queue grows without limit. The two runs appear side by side.
4. Press **3. Run the checks**.
5. Change the **writer queue limit** and run again to see the fetchers slow down to match the writer.

## Why it is built this way

- **One request in flight per host.** Overall throughput comes from crawling many hosts at once, not from hitting one harder. A 429 widens that host's gap and honours Retry-After.
- **Backpressure, not buffering.** The queue to the writer is bounded, so fetchers wait when writing is slow and memory stays flat.
- **Retry only what can recover.** A 503 is retried with jittered backoff. A login redirect or a block opens the host's circuit at once. A login wall is handed to a person, never worked around.
- **200 OK is not success.** Each source is checked for coverage and filled fields before release. A held source keeps serving its previous release.
- **The model proposes, code checks.** It must pick a known cause and quote a line that shows it. Otherwise the rules answer.

## Run it locally

```bash
cd projects/polite-crawl-quality-board
pip install -e ".[dev]"
uvicorn crawl.api:app --app-dir src --port 8080   # http://127.0.0.1:8080
PYTHONPATH=src python -m crawl.evaluate           # checks both crawlers, exit 1 on a failure
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to let a model diagnose failures. Without it the rules answer.

## Technical details

- **Stack:** Python 3.11, asyncio, FastAPI, one static page. No database; each run is independent.
- **Crawler** (`crawler.py`): a frontier queue, a pool of fetcher tasks, a per-host lock and next-allowed time, a bounded `asyncio.Queue` to one writer, up to four tries with full-jitter exponential backoff, a per-host circuit breaker and a dead-letter list.
- **Simulated web** (`web.py`): hosts answer in scaled time with status codes and a short wire trace (DNS, connection, response headers). No real site is contacted.
- **Release gate** (`quality.py`): coverage of at least 90% and every field at least 95% filled, compared with the previous release.
- **Diagnosis** (`diagnose.py`): five known causes, each tied to a marker that must appear in the quoted trace line.
- **Limits:** the "rendering pool" is a second request flag, not a real browser. Proxies and packet capture are not simulated. A production version would keep the frontier in a durable queue such as Kafka or SQS and spread hosts across workers by hash so pacing still holds.
