# Record sync and lineage desk

A warehouse fed by several business systems is only trusted if each record arrives once and in its newest form. This desk shows that on made-up clients, matters and time entries.

- **Move records:** send them through a faulty channel with four guards on or off, then reconcile.
- **Trace a field:** which warehouse columns and reports read a source field.
- **Who sees what:** role-based column masking and a matter wall, with the matching Snowflake statements.
- **Check your files:** paste two CSV exports and see missing, doubled, extra and changed records.

SQLite plays the warehouse. No Snowflake or MuleSoft account is connected, the generated Snowflake statements have not been run against one, and the faults are scripted. Nothing is stored and no model is called.

## Run

```
pip install -e ".[dev]"
pytest -q
uvicorn sync_desk.api:app --port 8080
```

## Claims and checks

See `docs/claims.md`.
