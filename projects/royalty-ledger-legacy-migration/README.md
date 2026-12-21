# Royalty ledger: legacy migration, exact allocation and versioned contracts

A Django service that takes over from an old royalty-processing system. It does the three jobs a platform like this has to get right at the same time: move the data across without losing or doubling anything while the old system is still taking writes, split each period's revenue among rights owners with rules that add up to the cent, and publish an API contract that the portals on top of it can rely on.

Open the live page and walk six steps. Every button calls the real API.

1. **The legacy system.** 60 usage reports (plays of recordings on three services, July to September) as the old system wrote them: three period formats, recording codes with and without dashes, play counts with commas, two shards, and a payout rounded one row at a time. Two rows are unreadable on purpose.
2. **Migrate.** The sync is keyed on the legacy id and compares a checksum, so a second run reports 58 unchanged. The two unreadable rows go to a quarantine table with the reason; they are not dropped and not guessed.
3. **The old system keeps changing.** Apply a batch of legacy writes (four edited rows, two new reports, one purged row). Reconcile names each difference: changed since sync, not yet migrated, orphaned in the new system. Sync closes the first two. The orphan stays listed for a person to review, because the sync never deletes.
4. **Allocate.** Each service's revenue pool is split by plays, then by ownership share (some recordings have two owners). Largest-remainder rounding makes the parts add back to the pool exactly. A recording with no registered owner goes to escrow; an owner under $1.00 is held for the next period. Running it again on the same inputs records nothing new; changed inputs make a new run and mark the old one stale. Parity then compares every owner with what the old system paid and shows where its row-by-row rounding drifted.
5. **Volume.** The same allocation core runs over 50,000 or 120,000 synthetic usage rows, checks the cents still add up and reports how long it took on this host.
6. **Versioned contracts.** The same statement line through `/api/v1` (flat, amount as text, deprecated, `Deprecation` and `Sunset` headers, link to its successor) and `/api/v2` (structured amount, rule version, staleness, cursor paging, one error shape). A contract check validates live responses against the published OpenAPI schemas.

The data is generated for the demo. The revenue pools, the $1.00 minimum and the ownership splits are invented and are not any real rate or statute.

## Run

```
pip install -e '.[dev]'
pytest -q
gunicorn royalty_ledger.wsgi:application --bind 0.0.0.0:8080
```

To run on PostgreSQL install the `postgres` extra and set `DATABASE_URL=postgresql://user:pass@host/db`. The live demo uses SQLite in a temp file and resets on restart.

## Technical details

- Django 5, no REST framework: plain views, one JSON error shape on v2. State lives in models: `LegacyUsage` (the export, values kept raw), `Usage` (typed columns, indexes on period and service and on recording), `Ownership` (share per owner, check constraint 1 to 100), `AllocRun` and `Line` (append-only, one run per period and input checksum), `Quarantine`, `SyncRun`.
- `service.sync` runs in one transaction. Insert, update or skip is decided by the SHA-256 of the legacy fields. A quarantined row is released the next time its legacy row parses.
- `service.compute` is a pure function over `(service, recording, plays)` tuples, so the same rules run on the 60 demo rows, on a 120,000-row batch and in tests. `largest_remainder` guarantees the parts sum to the total; the run raises if pool, paid, held and escrow ever disagree.
- The run's input checksum covers the period's usage checksums, the ownership table and the rule version. A different checksum means a new run; `stale` on v2 is set when the stored checksum no longer matches the current inputs.
- The step 5 volume run is in-process on synthetic rows and is not persisted; on a database the same work is bulk inserts plus the two indexes above.
- `infra/main.tf` sketches how the three seams in `service.py` (ingest and reconcile, allocation, statements) would run as separate ECS services over one Postgres instance. It has not been applied.
- The interface is plain HTML with labelled buttons and live regions.
- Deployment: one container, gunicorn with one worker and four threads, read-only root, state under `/tmp`.
