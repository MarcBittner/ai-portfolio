# legal-intake-rls-crm

A multi-tenant legal-intake CRM backend on real PostgreSQL. Three fictional law firms share one database. Inbound messages from people hurt in a crash, denied by an insurer or harmed in a hospital arrive as leads. An intake agent strips identifiers, applies filing-deadline and conflict rules written as code, retrieves from the firm's own playbook, drafts a reply, and waits for a person to approve it. The point of the build is the layer under that: row-level security that the database enforces, migrations that run under live traffic, and query plans and traces you can open.

**Live:** https://legal-intake-rls-crm.demo.tanglement.ai (synthetic data, no sign-in; pick a user in the header)

Independent portfolio demo built for Dench; not affiliated with Dench and not their product.

## Try this (about three minutes)

1. **Start here** has a guided walk with a Go button for each step.
2. **Pipeline:** open *Dana Whitfield* and press **Run intake agent**. Compare the raw message with *What the model would see* (phone and claim number replaced by code), read the filing window and conflict check, then the three playbook passages retrieved by full-text search and the drafted reply. **Approve and queue** puts it in a synthetic outbox and writes a hash-chained audit entry.
3. Open *Marcus Okonkwo*: the opposing party is one the firm already represents. Approve is refused by a database trigger (HTTP 409). Switch **Viewing as** to *Luis Ferreira* (intake) and try to clear the flag: refused. As *Maya Okafor* (admin) it clears.
4. As *Hana Mori* (read-only) run the agent on any lead: the policy says no and the page lists the policies on that table.
5. **Isolation:** 16 probes run live as non-owner roles (another firm's rows, forged identity, audit tampering, a read-only user writing). Then ask the database yourself: try to find another firm's data, or read `app.secret`.
6. **Performance:** measure the lead timeline (sequential scan over 300,000 rows), press **Apply migration 0004** while reads and writes run, measure again. Below it, the same RLS rule written two ways and a 41-query N+1.
7. **Migrations:** apply 0005 (a NOT NULL column added with batched backfill) under live traffic; the pipeline then shows a priority badge.
8. **Traces:** reproduce three failing requests and read the span of the statement that failed.

## Why this fits a founding engineer on a legal and medical AI product

- **Production-grade relational design:** schema, constraints, RLS on nine tables, role-based write policies, triggers for business rules, expand/contract migrations with a checksum runner.
- **Permissioning that cannot be skipped:** identity is a signed token verified inside the database; the API holds no superuser path for tenant reads; rules such as "only an admin clears a conflict" live in triggers, not in handlers.
- **Latency debugging across the stack:** real `EXPLAIN (ANALYZE, BUFFERS)`, p50 and p95, an unindexed foreign key, a per-row policy function that costs about 100x, an N+1, and per-request span traces.
- **RAG and agents with judgement:** retrieval is plain Postgres full-text search scoped by RLS; the model only rewrites a template, and code rejects any rewrite that invents a figure, drops the placeholder, cites an unseen passage or contains an identifier.
- **Legal and consumer data:** intake, statutes of limitation, conflict checks, insurance denials, medical claims, with PII redaction before any model call.

## Architecture

```
browser (vanilla JS, no build)            FastAPI (stateless per request)               PostgreSQL 15/16 (private cluster in the container)
  X-User: <demo user id>  ------------>   sign "<uid>.<sha256(secret.uid)>"  -------->   set_config('app.token', ..., is_local => true)
                                          one transaction per request, role app_user     app.uid()  SECURITY DEFINER: verifies the signature
                                          span per SQL statement -> trace ring           policies: firm_id IN (SELECT app.my_firms())
                                                                                         triggers: audit hash chain, conflict gates
```

- `src/intake_desk/migrations/`: 0001 schema, 0002 identity and policies, 0003 audit chain and guards run at boot; 0004 (index) and 0005 (NOT NULL column) are held back with `down` files so the walk can apply and roll them back.
- `migrate.py`: ordered files, per-file checksum (an edited applied file raises drift), `lock_timeout`, `-- migrate:no-transaction` for `create index concurrently`, `-- repeat` loops for batched backfills, per-step timings.
- `agent.py`, `rules.py`, `redact.py`, `rag.py`, `draft.py`: the intake pipeline. Code decides case type, filing window, conflicts and score; the model is optional.
- `probes.py`, `perf.py`, `evalrun.py`: the security sheet, the performance lab and the offline eval.

## Trade-offs

- **The identity token is a demo.** Production would use the auth provider's JWT and verify it in the database or at the edge. The shape (policies call a function that reads a transaction-local claim) is the same as Supabase's `auth.uid()`.
- **`sha256(secret || uid)` instead of HMAC** avoids a pgcrypto dependency; the uid has a fixed length, so length extension gives nothing. Use HMAC with a real key service in production.
- **Python service, not Next.js on Vercel or Cloudflare Workers.** The same design on a serverless runtime would use a pooled connection string (transaction pooling), keep the claim in `set_config(..., true)` per transaction, and avoid session-level state. Nothing here uses prepared statements or `SET` outside a transaction for that reason.
- **Template first, model second.** The draft is usable without a model. The shared CPU model is slow and small, so its rewrite is requested separately and is accepted only when it validates.
- **One shared database for the demo.** A visitor who rolls a migration back changes it for everyone; every held migration has a down file.
- **Full-text search, not vectors.** With a few playbook passages per firm, `ts_rank_cd` over a GIN index is exact, explainable and sub-millisecond. pgvector would be the next step once passages number in the thousands.
- **Filing windows are illustrative.** The table is a stand-in for reviewed per-state rules.

## Measured here

On a development machine (the live page measures its own host, so expect different absolute numbers):

| What | Before | After |
|---|---|---|
| Lead timeline, 301k rows, p50 | 24 ms, Seq Scan | 0.4 ms, Index Scan (about 60x) |
| Same RLS rule, 60k rows, p50 | 745 ms per-row function | 6.6 ms once per query (about 110x) |
| Pipeline list, 40 leads | 41 queries, about 5 ms local | 1 query, about 1 ms (about 87 vs 3 ms at a 2 ms round trip, arithmetic) |
| Migration 0004 under load | reads p95 about 34 ms (they were scanning), writes max about 40 ms | not blocked |
| Eval, 360 labelled messages | case type 98.9%, playbook top-3 100% | retrieval p50 0.4 ms |

The eval messages come from templates, so the scores are a regression floor, not a claim about real intake text; the page lists the misses.

## Run it

```bash
pip install -e ".[dev]"            # needs PostgreSQL server binaries: apt install postgresql, or PG_BIN=<dir>
./run.sh serve                     # http://127.0.0.1:8160, boots a private cluster and seeds in about 6 s
./run.sh test                      # 26 tests against a real cluster
./run.sh lint
```

## Tests

`tests/test_security.py` (every probe, probes leave no trace, cross-firm reads, forged token, SQL box limits, audit chain verifies and detects tampering, migration drift), `tests/test_agent.py` (redaction, filing windows, conflict matching, agent run and approve, conflict gate, expired window becomes a decline, role limits, model-draft validation, injected instruction never reaches the model), `tests/test_perf.py` (policy forms equal in rows but 3x or more apart in time, index migration flips the plan, expand/contract under live traffic, N+1 count, trace spans, failure diagnosis, eval floor).

## Technical details

- Python 3.11, FastAPI, psycopg 3 with two pools (owner for migrations and the lab, `app_user` for everything a user does), PostgreSQL 15 in the image.
- Seed: 3 firms, 9 users, 3,012 leads, 301,200 touchpoints, 17 playbook passages, deterministic ids (uuid5).
- The container runs one Postgres cluster in `/data/pg` (fsync off, demo only), rebuilt on every start.
- The model is reached through the shared gateway (`LLM_GATEWAY_URL`); no provider key is in the image.
