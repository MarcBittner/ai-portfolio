# Adjudication platform: two-way legacy migration and versioned partner APIs (Django, Flask, Postgres)

Replacing an old distributed system for adjudicating travel applications is risky for one reason: the old system keeps taking writes while the new one starts making decisions. This demo keeps the two consistent in both directions and gives partner teams API contracts they can rely on.

Open the live page and work down it. Every button calls the real API.

1. **The old system.** Three regional nodes, 120 cases, each node with its own name and date formats.
2. **Backfill.** Batches with a per-node watermark, so a stopped run resumes. The unreadable row is quarantined with its reason.
3. **The old system keeps writing.** Catch-up reads each node's change log. Replaying the log applies nothing twice.
4. **Decide and write back.** Each decision commits with an outbox message. A case edited on both sides is held as a conflict for a person to settle.
5. **Cutover check.** Row counts, field checksums, change-log lag, quarantine, conflicts and undelivered decisions. It says what still blocks.
6. **Partner contracts.** v1 (deprecated, sunset headers) and v2 (structured, cursor paging, idempotent filing, ETag checks), OpenAPI documents, and a gate that refuses a breaking change to v2.
7. **Query tuning.** The officer queue query with and without its partial index.

All data is generated. No real person, agency or case is behind it.

## Run

```
docker build -t adjudication . && docker run -p 8080:8080 adjudication
```

The container starts its own Postgres. To use another one, set `DATABASE_URL`. Tests need Postgres:

```
pip install -e '.[dev]'
DATABASE_URL=postgresql://user:pass@host:5432/db pytest -q
```

## Technical details

- **Django 5** (`platform_core`) owns the models, constraints and migration logic. **Flask 3** (`partner_api`) is mounted at `/partner` in the same gunicorn process.
- Partner reads go through the SQL views `partner_v1` and `partner_v2`, so a table change does not change a contract.
- Postgres does the consistency work: `SELECT ... FOR UPDATE`, `SKIP LOCKED` on the outbox, check and unique constraints, partial indexes, and the idempotency key's primary key for concurrent retries.
- Write-back compares the legacy row version the decision was made against. A mismatch is a conflict, not an overwrite.
- The old system is a set of tables in the same database, standing in for separate nodes. There is no network between them here.
- Not included: HTMX, Alpine.js, USWDS, authentication, Kubernetes and Terraform. The interface is plain HTML.
- The live demo runs a throwaway Postgres inside its container and resets on restart.
