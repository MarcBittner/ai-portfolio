# therapy-practice-claims-desk

![The session note step: raw transcript beside what the model received](docs/screenshot.png)

The backend of a solo therapist's practice, on real PostgreSQL. A note is drafted from a session transcript without identifying details reaching the model, the billing code is decided from the clock, a claim is submitted exactly once even when the network loses the reply, and insurer payments are reconciled against what was billed. One slow query is found, explained and fixed, and one failing request is followed through its trace to the cause.

**Live:** https://therapy-practice-claims-desk.demo.tanglement.ai · every client, clinician, payer, claim and transcript is invented.

Independent portfolio demo built for Orchid; not affiliated with Orchid and not their product.

## Why this fits Orchid

Orchid builds an AI-powered EHR for independent mental health professionals; the Senior Backend Engineer posting asks for Python and SQL depth, debugging, and client and server performance work.

| The posting asks for | Where it is here |
|---|---|
| Python, FastAPI-style services | `api.py` and eight small modules, typed, 42 tests |
| SQL expertise | constraints, a trigger that locks signed notes, partial unique indexes, `ON CONFLICT`, reconciliation as one `UPDATE ... FROM`, `percentile_cont` |
| Debugging and troubleshooting | step 5: a real 502, its trace down to the clearinghouse span, the cause, the data repair and the constraint that stops it recurring |
| Performance optimisation | step 4: `EXPLAIN (ANALYZE, BUFFERS)` before and after an index on 400,000 rows, and p50 and p95 from the requests the server actually handled |
| Healthcare judgement, startup ambiguity | the model words the note; code owns identifiers, billing codes and the lock. Each decision is small enough to ship this week |

## Try this (about five minutes)

Press **Walk me through it** on the first screen, or:

1. **Session note.** Open Camille Duarte and press *Draft the note*. The left box is the transcript with masked details highlighted; the right box is exactly what the model received. The transcript mentions risk, so signing asks for an acknowledgement. Sign, then press *Try to edit the signed note*: PostgreSQL refuses it and the refusal is in the audit trail.
2. **Billing code.** Drag the minutes slider across 52 and 53. 90834 becomes 90837 at the documented threshold. Switch on *crisis* and go past 74 minutes.
3. **Claims.** Submit Camille's note with *lose the first reply*. The clearinghouse accepts the claim and the reply is lost (504). The retry reuses the Idempotency-Key and returns the same claim. *Double-submit* sends two requests at once. Then ingest both remittance files: one claim is paid in full, two are part-paid, two are denied (authorization absent, missing provider NPI), and one payment matches no claim and is held for review. Ingest a file again and nothing changes.
4. **Query plan.** *Run the whole comparison* drops the index, runs EXPLAIN ANALYZE, sends 30 real requests, creates the index and repeats. Typical result on the demo box: about 26 ms and a sequential scan of 400,000 rows against 0.15 ms and an index scan; p95 of the HTTP request falls from about 32 ms to about 1.5 ms.
5. **Debug a request.** Submit Jonah Reyes's claim. It fails with 502. Open the trace: the failing span is the clearinghouse call, and the payer id sent was `441`. The directory id is `00441`; an import read it as a number. *Apply the fix* repairs the row and adds a `CHECK` so it cannot recur. Submit again.

## Architecture

```
browser ──► FastAPI ─┬─► phi.py         mask names, numbers, dates before any model call
                     │       │
                     │       ▼
                     │    model gateway    sees tokens; output validated, else rules write the note
                     ├─► cpt.py         minutes ──► code, a pure function
                     ├─► clearinghouse  dedupes on the claim control number; can lose a reply
                     └─► PostgreSQL     notes · note_audit · claims · remittance_lines · request_log
                              ▲          trigger notes_lock · unique (clinician_id, idempotency_key)
                              └──────── every request writes its spans (SQL, outbound calls) as jsonb
```

## Why it is built this way

- **The privacy boundary is code.** `phi.py` masks identifiers from the clinician's roster, relationship cues and patterns (phone, email, dates, addresses, member ids, ZIP) before the prompt is built. The model's reply is checked: unknown tokens, any identifier that was never sent, or a procedure code make the output invalid, and the rule drafter writes the note instead. The tag on every note says which one wrote it.
- **The model is never asked for a code.** `cpt.decide(minutes, crisis, interactive)` is the only place a code is chosen. A test asserts no code appears in the prompt.
- **Signed means locked, in the database.** A `BEFORE UPDATE OR DELETE` trigger rejects changes to a signed note, so a second code path, a script or a console session cannot bypass it. Corrections are addenda; the audit trail stores a SHA-256 of each version.
- **Idempotency is a constraint, not an `if`.** `INSERT ... ON CONFLICT (clinician_id, idempotency_key) DO NOTHING` makes concurrent duplicates wait on the unique index and then read the winner's row. A key reused with a different body is refused (422). A second key for an already-billed note is refused by a partial unique index on `note_id`. The clearinghouse call is retried safely because the claim control number is the dedupe key on its side too.
- **Reconciliation is set-based.** One `UPDATE claims ... FROM remittance_lines` classifies paid, part-paid (paid plus patient share is below the allowed amount) and denied. Remittance lines are keyed `(file_id, line_no)`, so re-ingest is a no-op.
- **Measurements come from real requests.** A middleware stores method, route, status, duration, index state and the span list for every API request; the p50 and p95 table is `percentile_cont` over that log.

Trade-offs taken on purpose: a private PostgreSQL inside the container (one image, nothing to provision) instead of a managed instance; synchronous psycopg and FastAPI's thread pool instead of async, because the work is database-bound and the code stays readable; the clearinghouse and the model gateway are stand-ins behind the same interfaces a real integration would use. I did not add a Ruby or Rust component: nothing here needed one, and a token piece would only be decoration.

## Run it

```
pip install -e ".[dev]"      # needs PostgreSQL server binaries (apt install postgresql) or PG_BIN=<dir>
./run.sh serve               # http://127.0.0.1:8150
./run.sh test                # pytest against a real PostgreSQL started for the run
```

Set `DATABASE_URL` to use an existing PostgreSQL instead (CI does). Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to let a model write the notes; without it the rules do.

## Technical details

Python 3.11, FastAPI, psycopg 3 with a connection pool, PostgreSQL 16 (initdb and pg_ctl run by the app, data under `PGROOT`), one static page without a framework.

| File | What it does |
|---|---|
| `api.py` | routes, request-log middleware, boot (cluster, schema, seed) |
| `schema.sql` | tables, the `notes_lock` trigger, idempotency and per-note unique indexes |
| `pg.py` | cluster lifecycle; pool; every statement becomes a trace span |
| `trace.py` | per-request span list (contextvar) |
| `phi.py` | masking, restore, and the raw-text segments the page highlights |
| `draft.py`, `llm.py` | prompt, output validation, rule drafter, gateway client |
| `cpt.py` | time bands, crisis units, add-on rule, fee schedule |
| `clearinghouse.py` | stand-in: payer directory check, dedupe, lost reply |
| `seed.py`, `transcripts.py` | invented practice, 6 transcripts, two remittance files, 400,000 legacy claims |

API: `GET /health`, `GET /api/overview`, `GET /api/appointments[/{id}]`, `POST /api/appointments/{id}/draft`, `PUT /api/notes/{id}`, `POST /api/notes/{id}/sign`, `POST /api/notes/{id}/addendum`, `GET /api/cpt`, `POST /api/claims` (header `Idempotency-Key`), `GET /api/claims`, `POST /api/remittances/{file}/ingest`, `GET /api/reconciliation`, `GET /api/claims/aging`, `GET /api/perf/plan`, `POST /api/perf/index`, `GET /api/perf/summary`, `GET /api/traces[/{id}]`, `POST /api/incident/fix`, `POST /api/reset`.

## Limits

Masking is pattern, roster and cue based: it misses spelled-out numbers and a name that appears with no cue and is not in the roster. A production version needs a trained de-identification model behind the same interface and a review of what counts as clinical content. The code table covers the common psychotherapy codes, not group, family or testing codes, and does not check payer-specific rules. The clearinghouse and model are stand-ins. Demo state is shared by every visitor; *Reset demo data* restores it. Timings are from a small shared box and will differ.
