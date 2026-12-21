# multisource-supplier-ingest-api

Supplier data for a multi-tenant risk platform arrives from many enterprise sources in different shapes. This service takes three of them (an ERP purchasing export as CSV, a supplier-portal pull as JSON, a partner EDI flat file), reads each with its own adapter into one record shape, checks every row against written rules, refuses a feed whose bad rows pass a threshold, and streams clean rows through a partitioned log into a store where every read is limited to one customer. Kill the consumer mid-batch and replay: no duplicate is written.

**Live:** https://multisource-supplier-ingest-api-demo.tanglement.ai · all suppliers, plants and parts are made up.

## Try it (about three minutes)

1. **ERP purchasing export (CSV).** Press "Validate": accepted, 0 bad rows. Press "Publish clean rows to the log": 240 rows over four partitions, lag shown for each.
2. **Crash and replay.** Press "Consume, crash after 100 rows", then "Consume all". Lag returns to 0 and the store ignores every replayed write.
3. **Supplier portal pull (JSON).** Quarantined: duplicates, an unknown country, negative lead times, a missing supplier id, a malformed id. Publishing is refused.
4. **Partner EDI flat file.** Quarantined: future dates, zero dates, truncated lines, "n/a" lead times. Truncated lines are reported as unreadable, they do not crash the run.
5. **A re-export we mostly hold already.** Accepted, but added value is about 8%.
6. **Query.** Search `alder`, or a part such as `PN-1100`, and follow the pivot to other suppliers of the same parts. Switch the customer in the drop-down: the other customer's records never appear.

## Why it is built this way

- **One adapter per source shape.** A new source is one small function; everything after it sees one record type.
- **A feed is judged by rules a person can read**, with the failing rows shown, not by one score.
- **The same supplier always goes to the same partition**, so one supplier's records stay in order.
- **Offsets commit after a batch**, so a crash replays that batch; the store write is keyed on customer, supplier, site, part and date, so replay changes nothing.
- **Reads are scoped to a customer** by the query, and the API rejects an unknown one.

## Run it locally

```bash
cd projects/multisource-supplier-ingest-api
pip install -e ".[dev]"
PYTHONPATH=src uvicorn supplieringest.api:app --port 8080
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, pydantic, one static page; in memory, 128 MB container, `GET /health`, `$PORT`.
- **REST:** `GET /api/feeds`, `POST /api/feeds/{id}/validate`, `POST /api/feeds/{id}/publish` (409 until validated and when quarantined), `POST /api/consume`, `GET /api/log`, `GET /api/search?tenant=&q=`, `POST /api/reset`.
- **Adapters** (`adapters.py`): CSV row, nested JSON document, `*`-delimited EDI line; each returns `None` for an unreadable row.
- **Rules** (`validate.py`): readable, supplier id syntax, country code, lead time 0 to 365, report date between 2015 and the data date, duplicate (customer, supplier, site, part, date). More than 2% bad rows quarantines the feed.
- **Log** (`stream.py`): 4 partitions by CRC32 of customer and supplier, a consumer group with committed offsets, lag per partition, a simulated crash before commit. It models broker semantics in one process; it is not a broker.
- **Store** (`index.py`): idempotent writes, tenant-scoped search with a part-to-suppliers pivot and a single-source flag.
- **Data:** deterministic, generated from fixed seeds in `data.py`.
