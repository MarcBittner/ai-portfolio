# recovery-telemetry-readiness-desk

Can this estate be restored after a ransomware attack, in what order, and what is in the way? This desk pulls backup, hypervisor and endpoint-security telemetry from three third-party APIs, joins it by host, scores each machine's recoverability, and lists the restore order from the dependency graph.

**Live:** https://recovery-telemetry-readiness-desk.demo.tanglement.ai · hosts, vendors and figures are simulated.

## Try this (about two minutes)

1. Press **1. Pull telemetry**. The ingest log shows what the integration had to survive: a short-lived token that expired mid-run (logged in again), a hypervisor API that answered 429 (waited, then resumed from the same page), and paging across all three vendors. Ten hosts come back.
2. Read the table. Four hosts are ready. Six are not: a database with a 70-hour-old backup, a domain controller whose only backup is deletable, a billing server with a stale backup, a stale snapshot and a dead endpoint sensor (not recoverable).
3. Read the restore order. Identity and databases come first, apps after them, the portal and edge last; a host that is not recoverable is marked as blocking everything that depends on it.
4. Press **2. Pull again after a vendor changes its schema**. The backup vendor now returns `data` instead of `items`, camelCase fields and millisecond timestamps. The log says so and the result is identical.

## Why this fits a senior backend role on a recoverability platform

- The hard part of a telemetry product is the third-party edge: authentication, rate limits, pagination and upstream format changes. They are the demo, not an afterthought, and each is covered by a test.
- Normalisation is one function with the renamed fields handled in one place; a test asserts that old and new schemas give the same assets.
- Scoring is plain, explainable rules, so every "at risk" has a stated reason.

## Run it locally

```bash
cd projects/recovery-telemetry-readiness-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn readiness.api:app --port 8080
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, in-memory, 256 MB container, `GET /health`, `GET /api/readiness?drift=true|false`.
- `vendors.py` simulates the three APIs deterministically against a fixed clock (token lifetime in calls, a burst limit per 10 seconds, page sizes 3 to 5, optional schema drift). `ingest.py` is the client: login, page, re-login on 401, back off on 429 without losing its cursor, normalise.
- `score.py` applies per-tier recovery-point targets, immutability, snapshot age and sensor state, and orders restores by dependency wave.
- The vendor APIs are mocks written for this demo. Nothing contacts a real service.
