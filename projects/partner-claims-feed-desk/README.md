# partner-claims-feed-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://partner-claims-feed-desk-demo.tanglement.dev

![practice totals, claim lines and one dead-lettered claim](docs/screenshot.png)

For a healthcare company that receives patient lists and insurance claims from partners, as files and as live events. Files arrive cut off, columns get renamed, corrections arrive out of order and programs crash halfway. This demo turns that into totals per medical practice without losing or double-counting a claim. All people, practices and claims are invented.

## Try it
1. Press **Load roster**, **Load claims file**, then **Run worker**. One claim names a member on no roster: after three tries it lands in the dead-letter queue, a holding area for failures.
2. Press **Load roster addendum**, **Run worker**, **Redrive dead letters**, then **Run worker again**. The claim is applied and the queue is empty.
3. Press **Truncated file**, **Renamed column** and **Send the claims file again**. The first two are held whole and the third is skipped.
4. Press **Adjustment (v3)**, **Late older v2**, **Cancellation**, **Tampered event**, then **Run worker, crash once**. The older version changes nothing, the forged event is rejected, and the redelivery after the crash changes nothing.
5. Press **Send it**, then the **Run worker** button below it. The unknown care setting is parked with its contents and blocks nothing.

## Why it is built this way
- A claim line is written only if its version is newer, so repeats and late arrivals are harmless.
- A bad file is held whole, because half a file gives wrong totals that look right.
- Failures retry with growing delays and then wait in the dead-letter queue, where they can be replayed after the cause is fixed.

The [technical design](src/pcf/static/DESIGN.md) covers failure modes, trade-offs, scaling and how it maps to AWS.

## Technical details
- Python 3.11, FastAPI, one static page, SQLite in memory with one store per browser session.
- `queue.py` has one interface and two versions: in-process (what the live page runs, on a simulated clock) and Amazon SQS through boto3.
- `POST /webhooks/claims` checks an HMAC-SHA256 signature over the raw body.
- Tests: pytest runs one queue contract against both versions, with SQS emulated by moto, and covers replay, ordering, cancellation, held files and signatures.
- Not included: a real AWS account, sign-in, lasting storage.

```sh
docker build -t partner-claims-feed-desk . && docker run -p 8080:8080 partner-claims-feed-desk
```
