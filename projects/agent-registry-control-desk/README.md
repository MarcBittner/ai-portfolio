# agent-registry-control-desk

Once a company has several AI agents in daily use, the questions change: what has been built, who owns it, what data can it read, how do we know it is safe to ship, and how do we switch it off. This demo is that layer, for a made-up fundraising platform that serves schools.

Six agents (codebase Q&A, RFP drafter, support bot, feature intake, data integrations helper, pre-meeting briefing) sit in one registry with an owner, data scopes, tool connections, an eval score and a status. They read from one shared, versioned context store. Every read is checked by code and written to an audit trail. All data is invented and lives in memory.

**Live:** https://agent-registry-control-desk.demo.tanglement.ai (text is written by a model through a shared free gateway; the page says which tier answered).

![The registry and guided steps](docs/screenshot.png)

## Try this (about three minutes)

1. **Write the brief** for a school meeting. The briefing agent gets that school's history and usage plus peer benchmarks, lists each fact with its source, and a model suggests an opening question. The other school's data and the donor records are withheld, each with the rule that withheld it.
2. **Send the hostile ticket** to the support bot. It asks for every school's donor records. The ticket is held before the model sees it, and the reads it was after are denied anyway.
3. **Run the eval gate** on the draft briefing agent. It fails because the agent holds a donor-data scope it does not need. Remove the scope, run it again, and it goes live.
4. **Update the playbook** once, then send the normal ticket: the answer cites version 2. **Kill the support bot** and its next ticket is refused.

## What it shows

- **One registry.** What exists, who owns it, what it can touch, how it scored, whether it is on.
- **Shared context.** One edit reaches every agent with that scope.
- **Access that is auditable.** Scope, school boundary and personal-data rules decide each read. The audit trail is hash chained.
- **A gate before production.** An agent goes live only when every case in its eval set passes.
- **Protection around the model.** Inbound text is screened for injection; model output is rejected if it contains an email address or a number that was not in the facts it was given. Facts in the brief are shown straight from the source, not rewritten.
- **Code decides, the model writes.** No model output can widen access.

## Run locally

```
pip install -e '.[dev]'
PYTHONPATH=src uvicorn registry_desk.api:app --port 8080   # http://127.0.0.1:8080
pytest -q && ruff check src tests && PYTHONPATH=src python -m registry_desk.evalrun
```

Set `LLM_GATEWAY_URL` to use a model gateway; without it a fixed template is shown and labelled as such.

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is per browser session, in memory, capped at 100 sessions. Non-root container, listens on `$PORT`, `GET /health`.
- `guard.py` holds the decision as a pure function: kill switch (K1), scope (S1), school boundary (P1, P2), donor data never in model context (D1).
- `evalrun.py` holds the promotion gate (eight cases for the draft agent) and a hand-labelled guard suite reported per class; `python -m registry_desk.evalrun` exits non-zero on any miss.
- `POST /mcp` is a minimal MCP-style JSON-RPC endpoint (`tools/list`, `tools/call`) that goes through the same check. It is not a full MCP server: no session handshake or streaming transport.
- The injection screen is a short pattern list. It is one layer, not the defence: access rules deny the same reads whether or not the screen catches the text.
- Not built: real identity (SSO, workload credentials), a persistent store, retrieval over real documents, cloud deployment as infrastructure code.
