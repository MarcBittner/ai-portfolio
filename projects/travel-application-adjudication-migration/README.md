# Travel application adjudication platform: legacy-to-Postgres migration and versioned API contracts

A Django service that replaces an old distributed system for adjudicating travel applications, with Postgres as the system of record, a migration that stays consistent while the old system keeps taking writes, and API contracts that front-end and partner teams integrate against. It does three jobs a platform like this has to get right at the same time: move the data across without losing or doubling anything while the old system is still taking writes, decide each application with rules that can be explained, and publish an API contract that other teams can build against without being surprised.

Open the live page and walk five steps. Every button calls the real API.

1. **The legacy system.** 36 applications as the old system wrote them: three date formats, names as `LAST, FIRST` or `First Last`, one-letter status codes, two shards. Two rows are unreadable on purpose.
2. **Migrate.** The sync is keyed on the legacy id and compares a checksum, so a second run reports 34 unchanged. The two unreadable rows go to a quarantine table with the reason; they are not dropped and not guessed.
3. **The old system keeps changing.** Apply a batch of legacy writes (four edited rows, two new filings, one purged row). Reconcile names each difference: changed since sync, not yet migrated, orphaned in the new system. Sync closes the first two. The orphan stays listed for a person to review, because the sync never deletes.
4. **Adjudicate.** Rules run on the migrated data and store a decision with its reasons and a rule version. Running them again on the same data records nothing new. Reconcile then shows parity: where the new decision agrees with the old system's and where it does not.
5. **Versioned contracts.** The same application through `/api/v1` (flat, deprecated, `Deprecation` and `Sunset` headers, link to its successor) and `/api/v2` (structured applicant, decision with reasons, cursor paging, one error shape). A contract check validates live responses against the published OpenAPI schemas.

The data is generated for the demo. There is no real person, agency or case behind it.

## Run

```
pip install -e '.[dev]'
pytest -q
gunicorn travel_adjudication.wsgi:application --bind 0.0.0.0:8080
```

To run on PostgreSQL install the `postgres` extra and set `DATABASE_URL=postgresql://user:pass@host/db`. CI runs the whole suite against a Postgres service as well as SQLite. The live demo uses SQLite in a temp file and resets on restart.

## Technical details

- Django 5, no REST framework: plain views, one JSON error shape on v2. State lives in models: `LegacyRecord` (the export, values kept raw), `Application` (typed columns, a check constraint, an index on status and id), `Decision` (append-only, one row per distinct outcome), `Quarantine`, `SyncRun`.
- `service.sync` runs in one transaction. Insert, update or skip is decided by the SHA-256 of the legacy fields. A quarantined row is released the next time its legacy row parses.
- `service.reconcile` is read-only. It compares the legacy table with the new one both ways, so a purged legacy row shows up as an orphan.
- Rules in `service.evaluate`: passport valid six months past filing, student category needs a sponsor, tourist stay over 180 days and two or more earlier denials go to an officer. A deny beats a refer. A decision is marked `stale` when the source row changed after it was made.
- Contracts: `contracts.py` holds the schemas, a small validator and the OpenAPI documents. `tests/test_contracts.py` checks live responses against them and checks that the validator rejects a broken payload.
- The interface is plain HTML with labelled buttons and live regions. It does not use HTMX, Alpine.js or USWDS.
- Deployment: one container, gunicorn with one worker and four threads, read-only root, state under `/tmp`.
