# partner-claims-feed-desk

Health partners send roster and claims data as batch files and as events. Files arrive cut off, columns get renamed, adjustments arrive out of order and workers die halfway. This demo moves that data into practice-level numbers without losing or double-counting a claim, and shows each failure as it happens.

**Live:** https://partner-claims-feed-desk-demo.tanglement.dev · all people, practices and claims are made up.

## Try this (about three minutes)

1. Load the roster and the claims file, then run the worker. One claim names a member who is on no roster: it retries with backoff and lands in the dead-letter queue.
2. Load the roster addendum, run the worker, redrive the dead letters, run the worker again.
3. Send the truncated file and the renamed-column file: both are held whole. Send the claims file again: skipped.
4. Send the adjustment, then the older version, the cancellation and a tampered event. Run the worker with one crash: the redelivery changes nothing.
5. Send the unknown care setting: it is parked with its payload and blocks nothing.

The [technical design](src/pcf/static/DESIGN.md) covers failure modes, trade-offs, scaling and the AWS mapping (S3, SQS with a redrive policy, RDS PostgreSQL).

## Run it locally

```bash
cd projects/partner-claims-feed-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn pcf.api:app --port 8080
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, `GET /health`, `$PORT`.
- **Queue:** `src/pcf/queue.py` has one interface and two implementations: an in-process one on a logical clock (what the live page runs) and an Amazon SQS adapter on boto3. One contract test runs both, the SQS one against an emulated service (moto). No AWS account is behind the public page.
- **Store:** SQLite in memory, one per browser session. A claim line is written only if its version is newer.
- **Webhook:** `POST /webhooks/claims` verifies an HMAC-SHA256 signature over the raw body.
