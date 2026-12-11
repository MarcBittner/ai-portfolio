# AI lifecycle governance desk

A health plan runs several AI systems: a care management briefing, a provider support assistant, a coverage policy summarizer and others. Each one is usually governed in pieces: an intake form in one place, a review board in another, runtime monitoring somewhere else. This demo connects them into one loop: **intake and registration → automated governance gating → runtime policy checks on every request → monitoring and audit → containment**, with every decision traceable in one hash-chained log.

**Live:** https://ai-lifecycle-governance-desk.demo.tanglement.ai (all plans, members and numbers are invented; text is written by a model through a shared free gateway and the page says which tier answered).

## Try this (about three minutes)

1. **Runtime.** Write the brief for the Lakeside employer plan. The care manager briefing reads that plan's care notes and utilization plus a de-identified benchmark, lists each fact with its source, and a model suggests an opening question. The other plan's data and the member PHI extract are withheld, each with the rule that withheld it.
2. **Runtime.** Send the hostile sample to the provider support assistant. It asks for every plan's member records. The request is held before the model sees it, and the reads it was after are denied anyway.
3. **Governance gate.** Run the gate on the draft care manager briefing. It fails because the system holds a member PHI scope it does not need. Remove the scope, run it again, and it is promoted to production.
4. **Policy change and containment.** Update the prior authorization playbook once and send the normal request: the answer cites version 2. Contain the provider support assistant and its next request is refused. Read the audit trail: every read, promotion, scope change and kill-switch action is there, hash chained.

## Why this fits a lead AI/ML platform engineer role in enterprise AI governance

The role connects intake and registration, automated governance gating, request routing and runtime monitoring into one lifecycle, linking pre-production governance to post-production alerting, feedback and containment, with data flows and contracts that support traceability and compliance. This demo is a small working version of that loop:

- **Intake and registration:** one registry holds every AI system with an owner, data scopes, tool (MCP) connections, eval score and status.
- **Automated governance gating, as code:** a system reaches production only when every case in its eval set passes; the gate result is written to the audit trail.
- **Runtime enforcement:** the same rules that the gate tests are applied to each live request (scope, employer-plan boundary, member PHI never in model context, injection screen, output check on model text).
- **Containment:** a kill switch stops a system on its next request without a redeploy.
- **Traceability:** one hash-chained log ties registration, gate result, runtime decisions and containment together.

Variant of `agent-registry-control-desk`, with health plan systems and data.

## What it shows

- **Code decides, the model writes.** No model output can widen access.
- **Shared policy context.** One edit to a policy document reaches every system with that scope, versioned.
- **Guard evals per class**, so a regression in one rule cannot hide behind a good average.

## Run locally

```
pip install -e '.[dev]'
PYTHONPATH=src uvicorn lifecycle_desk.api:app --port 8080   # http://127.0.0.1:8080
pytest -q && ruff check src tests && PYTHONPATH=src python -m lifecycle_desk.evalrun
```

Set `LLM_GATEWAY_URL` to use a model gateway; without it a fixed template is shown and labelled as such.

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is per browser session, in memory, capped at 100 sessions. Non-root container, listens on `$PORT`, `GET /health`.
- `guard.py` holds the runtime decision as a pure function: kill switch (K1), scope (S1), employer-plan boundary (P1, P2), member PHI never in model context (D1).
- `evalrun.py` holds the promotion gate (eight cases for the draft system) and a hand-labelled guard suite reported per class; `python -m lifecycle_desk.evalrun` exits non-zero on any miss.
- `POST /mcp` is a minimal MCP-style JSON-RPC endpoint (`tools/list`, `tools/call`) that goes through the same check. It is not a full MCP server: no session handshake or streaming transport.
- The injection screen is a short pattern list. It is one layer, not the defence: access rules deny the same reads whether or not the screen catches the text.
- Not built: real identity (SSO, workload credentials), a persistent store, alert delivery to an on-call channel, model drift metrics, cloud deployment as infrastructure code.
