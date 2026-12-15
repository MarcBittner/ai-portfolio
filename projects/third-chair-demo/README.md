# Unlicensed-use intake desk (third-chair-demo)

A synthetic, runnable demo of the hardest problem in a music-rights monitoring backend: pulling tens of millions of
posts a month from unreliable sources, cheaply, **without losing or double counting a post**, then turning the
unlicensed ads among them into cases and licensing revenue. It is the ingestion layer, not the legal workflow.

## Why this fits Third Chair

Third Chair scans social and ad platforms for commercial use of a client's music and tells licensed from unlicensed use
and user content from advertising. The Senior Software Engineer (Data Platform) role is the intake: crawlers, third-party
data providers, proxies, rate limits, retries, vendor choice, queues and consumers, observability and cost. This demo
shows that exact loop on invented data:

- **Idempotent intake.** `(source, post_id)` is a primary key; every delivery is `INSERT OR IGNORE`, so a repeated page
  moves `deduped`, never `queued`. The identity `fetched = queued + deduped + dead-lettered` is checked live.
- **Five scripted faults:** 429 storm (exponential backoff), outage (circuit breaker, cursor held), schema change
  (dead-letter, then a mapping proposed and **verified by code** before replay), duplicate delivery, late event
  (withheld posts; the reconciliation shows the gap and Repair re-pulls by id).
- **Deterministic decisions.** Track match (exact, edit-tag-stripped, fuzzy token overlap) and ad-vs-user-content
  (weighted signals) are plain code with scores. The narration is built from the rule evidence; no model decides.
- **Cost per 1,000 posts per source,** including what retries and duplicate deliveries cost, and a build-vs-buy panel
  projected to 30M posts a month from the retry overhead measured in the run (all prices invented).

## Screens

1. **Source health**: per-source rate limit, 429s, retries, backoff, cost per 1,000, fetched/deduped/queued, dead-letter list, event log, break buttons.
2. **Match queue**: post, matched track, ad or user content with the rule's signals, confidence, spend estimate; filter to unlicensed ads.
3. **Case and reconciliation**: evidence and Monitor, Enforce, License progression; per source and day manifest vs ingested vs cases with Repair; vendor panel.

## Data

400 synthetic posts, 60 fictional tracks, 3 invented sources (ClipStream, AdShelf, VendorPulse), seeded (`SEED=25`) so
**Reset** reproduces the same run. Nothing is scraped. Storage is in-memory SQLite (labelled; the design is the same on
PostgreSQL with a unique index).

## Run

```
pip install -e ".[dev]" && uvicorn third_chair.api:app --port 8080
```
Press **Arm scripted faults**, then **Run to end**: the reconciliation shows a gap and dead letters; replay the
dead letters and **Repair all gaps** to balance it. `GET /health` for liveness.
