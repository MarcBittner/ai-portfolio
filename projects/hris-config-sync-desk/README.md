# hris-config-sync-desk

People data reaches one employee record from several systems: an HRIS for who works here, a payroll system for what they are paid, an applicant tracking system for who starts next month. Each of those is a connector, and each connector here is a **configuration**, not code: how it authenticates, how it pages, how it retries, which of our fields it is allowed to write, and how each vendor field maps to ours. A new vendor is a new config.

The page shows the parts that decide whether an integration can be trusted: retries that survive expired tokens, rate limits and 5xx errors; writes that are safe to repeat; records that are held instead of half written; and a trace for every employee that answers "where did this salary come from?". A model drafts connector configs and explains held records. It only proposes: code checks every line it writes before anything can change. All people and vendors are invented.

**Live:** https://hris-config-sync-desk.demo.tanglement.ai (always on, no sign-in).

## Try it in three minutes

1. **Run HRIS sync.** The access token expires after page 1, so the run gets a 401, refreshes the token and retries. Page 3 answers 429 and the run waits the Retry-After it was given. 18 employees are created. Two are held, not guessed at: one with a hire date of February 30th, one with no work email.
2. **Run payroll sync.** Page 2 fails with a 500 and then a 503 and is retried with backoff. Payroll may write only salary and pay frequency and may not create people, so an unknown employee number is held. Nine more are held because the vendor renamed `base_pay` to `annual_base_pay` for part of the file.
3. **Ask the model about a held payroll row.** It names the field that replaced the missing one. Code turns that into a config change (read `base_pay`, or `annual_base_pay` when it is absent) and dry-runs it against every held and every already-good record. Only a change that fixes held records and alters no good one can be applied. Apply it and run payroll again: 7 people update, 10 are unchanged, 3 stay held for their own reasons.
4. **Click an employee.** The trace lists every run that touched them, each field's raw vendor value, the transform, the result, and which connector owns each value now.
5. **Draft a connector for a new vendor.** The ATS hire feed sample is filled in. The model writes the mapping one line per field; code checks each line against every sample (does the path exist, is the transform allowed, does the result validate). Failed lines go back to the model once with the reason, and passing lines are kept. **Add and run** creates the three new hires through the same engine.

The **Integration health** table shows runs, requests, errors, retries, error rate and held records per connector. Every model answer says which model answered; if the gateway is down or the box is unticked, a scripted fallback (name and value-shape matching) answers and says so.

## Why it is built this way

- **Connectors are data.** Mapping, auth style, paging, retry policy and field ownership live in one JSON config per vendor, so adding a vendor or fixing a renamed field is a reviewed config change with a history, not a deploy.
- **Field ownership.** Each connector may write only the fields it owns. Payroll cannot overwrite a title; the HRIS cannot overwrite pay. Two systems disagreeing becomes visible instead of a last-writer-wins race.
- **Hold, do not guess.** A record that fails mapping or validation is held whole, with the reason and the raw record kept, and earlier good data stays as it was. Fixing the config and re-running is the recovery path, and it is safe because every write is an idempotent upsert keyed by employee id.
- **The model drafts, code decides.** The model's output is parsed into a fixed shape (target, path, transform) and every line is executed against real sample records before it counts. Its picks for a renamed field must be one of the fields actually present. A small model that gets a line wrong costs one repair round, not bad data.
- **One trace per person.** Support questions about integrations are almost always about one employee. The trace answers them without reading logs.

## Technical details

Run it:

```bash
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn hrissync.api:app --port 8080
```

| Piece | File |
|---|---|
| Canonical employee model, transform vocabulary, record mapping and validation | `src/hrissync/mapping.py` |
| Sync runner: token refresh, Retry-After, backoff, field ownership, idempotent upserts, held records, traces, dry run | `src/hrissync/engine.py` |
| Stand-in vendor APIs with injected faults, and the two connector configs | `src/hrissync/vendors.py` |
| Explain-and-fix for held records; config drafting with per-line checks and a repair round | `src/hrissync/agent.py` |
| HTTP API (OpenAPI at `/docs`) and the page | `src/hrissync/api.py`, `src/hrissync/static/index.html` |

Transforms: `copy`, `trim`, `lower`, `upper`, `date:<strptime format>`, `dollars_to_cents` (exact decimal, rejects fractions of a cent), `enum` (normalised, with per-connector overrides such as `leave` to `ON_LEAVE`), `name_first`, `name_last`. A mapping's `source` may be a list; the first path present wins, which is how a vendor rename is absorbed without breaking older records.

Limits: state is in memory, one workspace per browser tab. Vendors are in-process stand-ins; waits are recorded, not slept. OAuth is the client-credentials shape only (no real token endpoint). The engine is Python for a small always-on container; the same design (config-driven connectors, ownership, idempotent upserts, held queue) carries directly to a JVM service.

The model is reached through a shared OpenAI-compatible gateway (`LLM_GATEWAY_URL`). Replies from its small CPU fallback are labelled as such.
