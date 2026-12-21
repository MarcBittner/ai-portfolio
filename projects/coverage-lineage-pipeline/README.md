# Coverage lineage pipeline

Insurance carriers send coverage data in different shapes. This demo takes three of them (a CSV-style feed, a JSON feed and an ACORD-style feed), turns them into one canonical coverage record, and publishes that record as a versioned data contract. Nothing is published unless it passes the quality gate, and every published field can be traced to the exact source line and transform behind it.

## Try it (about 3 minutes)

1. Open the page. The quality card shows records in, published and rejected, and which rule rejected them.
2. Click any published row. You get the raw source record (with its hash), then each canonical field next to the raw field, raw value and transform that produced it.
3. Click "2026-06-01" under step 1. One coverage code changes meaning on 2026-05-01, so the same raw code now maps to a different coverage type. Rows show which reference-data version applied.
4. Scroll to the rejected table and click a row to see why it was held back (negative limit, expiry before start, unmapped code).
5. Try the three contract changes at the bottom. Adding an optional field is compatible; renaming a field or adding a required one is breaking, and the response says so.

## What it shows

- Pipeline: ingest, normalise, quality-check, publish, rebuilt on every request from the raw feeds.
- Data store: SQLite with raw, reference, coverage, quality and lineage tables.
- Effective-dated, versioned reference data: coverage code mappings with valid-from and valid-to.
- Data contract: a typed v1 schema served by the API, with a compatibility check before it changes.
- Lineage and data quality: per-field lineage rows and per-rule rejection counts.

## Technical details

Python 3.11, FastAPI, pydantic v2, SQLite (standard library). All data is synthetic. `GET /api/coverage`, `/api/trace/{id}`, `/api/quality`, `/api/contract`, `/api/reference`, `POST /api/contract/check`, `GET /health`. Run: `pip install -e .[dev] && pytest -q && uvicorn coverage_lineage.api:app`.
