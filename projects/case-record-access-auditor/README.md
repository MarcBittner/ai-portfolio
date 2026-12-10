# Case record access auditor

Can a caseworker in one county read a child's case record in another? This demo calls every endpoint of a sample social-services API as every user, shows each leak, then closes that whole class of bug with controls built into the product.

**Live demo:** https://case-record-access-auditor.demo.tanglement.ai

![Audit results](docs/screenshot.png)

## Try it (about 3 minutes)

1. The page opens on an audit with no controls: 6 of 10 endpoints leak. Press **Replay** on any finding to see the exact request and the records returned.
2. Tick **Row guard**. The data layer now scopes every query to the caller, and five leaks close without editing an endpoint. A hand-written export query still gets through.
3. Tick **Egress check**. Every response row is checked again on the way out. Nothing leaks, and legitimate users get the same rows as before.
4. Press **Write leadership brief** for a plain-language summary of the risk and what to do.

## Why it is built this way

- **Test behaviour, not source.** A keyword scan of the handlers misses two of the six bugs: both mention "county" and still leak. Replaying requests catches all six.
- **Two layers, because one has gaps.** The row guard stops the common mistake once for every endpoint. The egress check covers the query that went around it.
- **The fix list stays.** Controls buy time; each finding still names its code fix.
- **Code decides, the model explains.** Findings and severity come from plain code. A language model only rewrites the brief, and code rejects it if it cites a finding or number the audit did not produce.

## Run it locally

```bash
pip install -e .[dev]
uvicorn cra.api:app --port 8080
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page. No database; all data is synthetic and in memory.
- `app_under_test.py`: ten handlers, some deliberately vulnerable (lookup by id only, unchecked child records, unfiltered search, county taken from the query string, unchecked write). The access rule lives in one function, `entitled`.
- `audit.py`: replays each endpoint with every user and parameter, and compares each returned row with that rule. The row guard filters inside the data layer, like a database row-level security policy; the raw-query path skips it on purpose.
- Evaluation (`GET /api/eval`): ten hand-labelled endpoints, replay against the keyword scan, plus a gate that fails if any labelled bug is missed, any safe endpoint is flagged, a leak survives both layers, or a legitimate read is lost. It is a regression check on one sample API, not a benchmark.
- Model calls go through the shared gateway (`LLM_GATEWAY_URL`). Without it the code-written brief is shown and the page says so.
- Not covered: field-level permissions, authentication, aggregate-count inference, and audit logging.
