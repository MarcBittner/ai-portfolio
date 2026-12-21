# crm-warehouse-sync-lab

Pulls deals out of two CRMs that speak different dialects, lands them in one SQL warehouse, matches the accounts across both, and lets you query the result alongside 300,000 activity rows. The first screen is the sync; the second is a read-only SQL console with ready-made queries.

**Live:** https://crm-warehouse-sync-lab-demo.tanglement.ai  (fictional companies and numbers)

## Try this (about 3 minutes)

1. **Full sync.** Press *Full sync*. Salesforce-style records arrive in 3 pages, HubSpot-style records in 5. Stages are renamed to one set, amounts become numbers, and the same company written two ways ("ACME ROBOTICS", "acmerobotics.example") ends up as one account. Some Salesforce records have no account and are rejected with the reason shown.
2. **Break it.** Tick the 429 box and sync again after *Reset warehouse*. Both APIs refuse every third call; the client waits (simulated, doubling each time) and still gets every record. The table shows how many 429s were retried.
3. **Incremental.** Press *Change some records, then incremental sync*. Only the five changed records per CRM are fetched, and they are counted as updates, not new rows.
4. **SQL.** Press *Accounts in both CRMs*, then *Touches per open deal*, which joins deals to 300,000 activity rows, then *Monthly activity trend* (a window function). Try `DELETE FROM deals`: the console refuses.

## Why it is built this way

- Each source has its own client function and normaliser; adding a third CRM means one new pair, not a rewrite.
- Watermarks are stored per source, so a failed source does not block or reset the other.
- Upserts are keyed on `(source, source_id)`, so re-running a sync is safe.
- The SQL is plain ANSI (CTEs, joins, window functions) so it ports to Snowflake as written.

## Technical details

- Backend: FastAPI (`src/crm_sync/api.py`), Python 3.11. Frontend: one static page, no build step.
- `sources.py`: Salesforce-shaped (`nextRecordsUrl`-style offset paging, `SystemModstamp`) and HubSpot-shaped (opaque `after` cursor, nested `properties`, string amounts) fakes, each with an injectable 429 limiter.
- `sync.py`: paging loops, retry with exponential backoff (4 retries, then that source reports an error), normalisers, upsert, per-source watermark, `sync_log`.
- `warehouse.py`: in-memory SQLite; `activity` is generated with a recursive CTE at start. Console: one statement, SELECT/WITH only, `query_only`, 200-row cap, 4 s budget via progress handler.
- State lives in memory and is rebuilt on start. Tests: `pytest` in `tests/`.
