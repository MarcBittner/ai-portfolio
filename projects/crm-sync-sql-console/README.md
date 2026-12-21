# CRM sync + SQL console

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Pull contacts out of third-party CRM APIs, keep them in one table, and answer questions about 300,000 product usage events with SQL.

## What it shows

1. **Integrations.** Two simulated CRM APIs, one Salesforce-shaped (cursor paging, nested account, mixed-case ids) and one HubSpot-shaped
   (`after` token paging, everything under `properties`, upper-case emails). The sync loop pages through both, retries a 429 with the
   server's wait time, drops a duplicate record, rejects records with no email, and stores an upsert per source.
   A second, incremental run asks only for records changed since the saved watermark.
2. **SQL on a large table.** `events` holds 300,000 rows. The console runs one read-only SELECT with a 200-row and 4-second cap, so
   joins between synced contacts and events (accounts by API calls, people present in both CRMs, running totals with a window function,
   contacts with no usage) are a click away.
3. **Backend and frontend.** FastAPI and Python for the sync and the guarded query path; a React + TypeScript front end.

## Try it (3 minutes)

1. Click **Full sync salesforce**. The log shows one 429 and the retry, one duplicate dropped, three records rejected.
2. Click **Full sync hubspot**, then **Incremental**: nothing new is fetched.
3. Click *People in both CRMs*, then **Run query**. Then *Accounts by 30-day API calls* and *Weekly active contacts*.
4. Type `DELETE FROM events` and run it: it is refused.

The two APIs are simulated inside this app so the demo needs no credentials; the retry, paging and normalisation code is the same shape a real client has.

## Technical details

- `sources.py` the fake APIs; `sync.py` paging, retry/backoff (sleep is injected), normalisation, upsert, watermark, run log.
- `guard.py` SELECT-only through the SQLite authorizer, one statement, row cap, progress-handler timeout.
- `data.py` builds the schema and 300k events with one recursive CTE at start-up; state lives in `/tmp`.
- Tests: `pytest` covers the 429 retry and give-up, duplicates and rejects, incremental, cross-source match, write refusal, runaway-query stop and the HTTP flow.
- Run: `docker build -t crm-sync . && docker run -p 8080:8080 crm-sync`.
