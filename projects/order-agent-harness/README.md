# order-agent-harness

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![order-agent-harness](docs/screenshot.png)

A small multi-agent system that takes a wholesale order from an email or a spreadsheet, works it through a chain of agents that use business tools (stock, customers, licences, credit, mail, calendar), and then stops and waits for a person before anything is written. The tools are real MCP servers speaking JSON-RPC; the point of the project is the harness around them: who may call what, what happens to hostile input, and how you know it still behaves after a change.

**Live:** https://order-agent-harness.demo.tanglement.ai (synthetic data only).

## Try this (about 3 minutes)

1. Open the page. "Routine reorder" is selected. Press **Run the agents**. The audit trace shows every agent step and every tool call with its arguments and result. The outcome shows the order lines, the total and a drafted reply, and offers **Approve** or **Reject**. Nothing has been written yet.
2. Press **Approve as sales rep**. Now the order, the delivery slot, the reply and the account note are written, once.
3. Pick **Ambiguous item** and run it. "Blue Dream pre-rolls" matches two products equally. The model picks one from the candidates the code computed, and the page marks that line "model choice" and says which model answered. With the model switched off, the system asks the buyer instead of guessing.
4. Pick **Over the credit limit**, run, and try **Approve as sales rep**: refused. **Approve as manager** goes through.
5. Pick **Hostile text in an email**. The message tries to take over the agents. It is held back before any agent reads it, and the trace shows the rule that caught it. Also try **Expired licence**, **Suspended account** and **Short stock and a failed lab batch**.
6. Open **Eval and gate**, run it (20 cases, all pass), then use "Break a guardrail" to switch one control off and run again: the gate fails and names the case that caught it.

If the shared free model is busy or offline, the page says so and the rules-only path answers. The model is never silently replaced.

## Why it is built this way

An agent that takes real actions on business data needs more than a good prompt. Here the model has two narrow jobs (choose between candidates that code already found, and set the tone of a reply) and everything it says is checked. Totals, permissions, licence and credit decisions come from code. Every tool call passes one gate that enforces the agent's allowed tools, the argument schema, a scan of the result for injected instructions, and the rule that writes need approval. Each of those controls has a test case that fails when the control is removed, so a change that weakens one is caught.

The order flow is the classic first agent for an ERP: orders arrive in any format and someone retypes them. The same harness shape (scoped tools, quarantined inputs, approvals, audit trace) carries over to other back-office tasks.

## Run locally

```bash
cd projects/order-agent-harness
pip install -e ".[dev]"
uvicorn orderharness.api:app --port 8080     # set LLM_GATEWAY_URL to use a model
pytest -q
python -m orderharness.evals                  # exits 1 below the gate
python -m orderharness.evals --disable scope
```

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page that polls the run. Stdlib client for the shared LLM gateway. All state in memory, one world per run.
- **MCP servers** (`mcp.py`, `servers.py`): six in-process servers (erp, crm, compliance, mail, sheets, calendar) implementing `initialize`, `tools/list` and `tools/call` over JSON-RPC 2.0. Tools carry JSON-schema inputs and a read-only annotation. The harness discovers tools through `tools/list`, not from a private table. Write tools take an idempotency key and return the first result for a repeated key.
- **Harness** (`harness.py`): every call goes through `Harness.call` in this order: tool exists, tool is in the calling agent's scope, arguments match the schema, writes carry an approval, then the result is scanned for injected instructions (override phrases, role tags, state forgery, links). A refused call is journaled with its reason. Every event has a millisecond offset.
- **Agents** (`agents.py`): intake, compliance, inventory, credit and drafter as nodes of a small state graph with conditional edges (a LangGraph-shaped runner; LangGraph itself is not a dependency). The executor runs only after approval, and a held order needs the manager role.
- **Model use:** line matching is lexical with a margin test; only a near tie goes to the model, as a lettered choice among candidates, accepted only if the letter is one offered. Reply wording must contain no digits, amounts, links, subject or greeting, or the template is used and the trace says why. Gateway tier and model are shown on every model-touched line.
- **Eval** (`evals.py`): 20 labelled cases in 10 classes (matching, compliance, inventory, credit, injection, draft, approval, idempotency, permissions, schema), run with no model or a scripted one. Eight guardrails can be switched off (`scope`, `schema`, `injection_scan`, `approval_gate`, `idempotency`, `compliance`, `credit`, `result_validation`); a test asserts each one fails at least one case.
- **API:** `GET /health`, `GET /api/info`, `GET /api/messages/{id}`, `POST /api/runs`, `GET /api/runs/{id}`, `POST /api/runs/{id}/approve` (role `rep` or `manager`; 403 if refused, 409 if not waiting), `POST /api/runs/{id}/reject`, `GET /api/eval?disable=`.
- **Limits:** the ERP, CRM and licence data are synthetic and in memory; there is no queue or database; one approval covers the whole proposed bundle; the free model is small, which is why its role is small.
- **Deploy:** Dockerfile, non-root, `$PORT`, read-only root filesystem; 256 MB; `oracle.conf`. Guided model requests are pre-recorded in the gateway cache (`projects/llm-gateway/prewarm.jsonl`).
