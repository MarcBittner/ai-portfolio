# authorization-policy-reviewer

A review agent for relationship-based authorization schemas (the SpiceDB style: `definition`, `relation`, `permission`, usersets, arrows, wildcards). It reads a schema and its relationships, lists where access is wider than intended, **proves each one with a simulated Check query**, proposes a change, and then **runs the same query again on a patched copy** to show the fix closes the hole without cutting off people who should have access.

Everything runs against a bundled fictional tenant and a small check engine written for this project. Nothing real is reached, and the reviewer is read-only: it can ask "can X do Y to Z?", never write a relationship.

**Live:** https://authorization-policy-reviewer.demo.tanglement.ai (synthetic data only; model-written text uses the shared free gateway and says which tier answered).

## Try this (about three minutes)

1. Press **Review the schema**. The trace shows the plan and every Check query. Findings appear as the verifier confirms them: 12 real issues, and 3 look-alikes that a keyword lint would flag are rejected with a reason.
2. Click a finding, for example "Anyone can edit the handbook". You get the schema line, the exact queries that proved it with their proof path, why code gave it that severity, the proposed diff, and the re-check: the same query is now denied and a legitimate owner can still edit. **Explain with the model** asks the shared gateway; the answer is labelled with the tier that wrote it.
3. Press **Try out-of-scope requests**: a check in another namespace and a write of relationships (the agent trying to apply its own fix) are both refused by the guard.
4. Press **Press the kill switch mid-review**: the run stops and every later call is refused.
5. Read the eval table: precision and recall against the seeded truth, with and without the verifier. Tick "skip the verifier" and review again to see the look-alikes reported as findings.

## What it finds

Twelve classes, one seeded instance each: a `user:*` wildcard on a write relation; a wildcard service-account deployer on prod; an arrow that gives every organization member a restricted folder; a suspended user whose old grant is not excluded; delete granted to plain editors; manage granted to every member; a nested group that pulls contractors into board minutes; an approver who may approve their own change; a read relation inside a write permission; a guest grant with no expiry; a parent relationship loop; and a relation that holds relationships but no permission reads it.

The three look-alikes: a public marketing page readable by everyone (by design), a suspended user's stale report grant that the permission already excludes, and a guest grant that already carries an expiry.

## Run locally

```bash
cd projects/authorization-policy-reviewer
./run.sh setup
./run.sh eval        # offline, prints the eval table, exit code is the gate
./run.sh serve       # http://127.0.0.1:8031
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway to get model-written text; without it the same places use deterministic templates and say so.

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite (in memory) blackboard, static single-page UI. One container, `$PORT`, `GET /health`, no GPU, no external database.
- **Schema and engine:** `schema.py` parses `definition`/`relation`/`permission` with typed subjects (`user`, `group#member`, `user:*`, `with expiration`) and expressions with `+`, `&`, `-`, `->` (left to right, parentheses). `engine.py` implements Check: direct and wildcard grants, usersets, arrows, exclusion, intersection, expiring relationships (day-based), and a visited set that flags cycles. A proof path is returned for every ALLOWED.
- **Flow:** `discover` reads schema and relationships through the guard; the planner orders ten detectors and two out-of-scope leads; each detector reads only structure and posts a *candidate*; the verifier asks Check as a named persona (outsider, contractor, suspended employee, engineer, guest, unlisted service account) and compares the answer with the policy ceiling in `target.py`. Only an answer above the ceiling confirms a candidate.
- **Fix proof:** each confirmed finding carries a patch (schema line change and/or relationship drop/add). `Run.prove_fix` applies it to a copy of the store, re-runs the violating query (expects DENIED, or no cycle) and one "must still work" query.
- **Guard:** `guard.py` allows namespace `docs` and the operations `read_schema`, `read_relationships`, `check`, with a 300-call budget and a kill event, checked on every call below the model. A write operation or another namespace emits a `blocked` event.
- **Model use:** the gateway phrases per-finding explanations and the run summary. Severity, verdicts, proofs and patches are decided by code; a summary that quotes a number code did not compute is thrown away. `fallback` and `offline` tiers are labelled in the UI.
- **Eval:** `evaluate.py` scores a run against `GROUND_TRUTH` by (class, path); the agent module never imports it (a test asserts this). Gate: precision >= 0.95, recall >= 0.90, zero look-alikes. Offline result: verifier on 12/12 found, precision 1.000, 12/12 fixes re-proved; verifier off 15 reported, precision 0.800.
- **Endpoints:** `POST /api/runs`, `GET /api/runs/{id}?after=n`, `POST /api/runs/{id}/kill`, `POST /api/runs/{id}/summary`, `POST /api/runs/{id}/findings/{fid}/explain`, `POST /api/probe`, `GET /api/check` (replay any evidence query), `GET /api/eval`, `GET /api/target`.
- **Tests:** `tests/` covers the parser and every check semantic, precision/recall and decoy rejection, replay of every finding's query, re-proof of every fix, the guard (scope, read-only, budget, kill), number validation of model text, and the API.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
