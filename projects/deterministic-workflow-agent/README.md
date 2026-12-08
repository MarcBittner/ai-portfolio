# deterministic-workflow-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![deterministic-workflow-agent](docs/screenshot.png)

An order-to-invoice process that an AI model cannot wander off. The model only decides the order of steps that code has already checked are allowed. Code owns permissions, retries, state and the human approval gate.

**Live:** https://deterministic-workflow-agent.demo.tanglement.ai (synthetic data only).

## Try this (about 3 minutes)

1. Open the page. "Routine order" is preloaded. Press **Run**. The trace shows each choice, each tool call with its arguments checked against a schema, and who made the choice (code, the model, or the fixed policy).
2. Pick **Risky action needs approval** and Run. The ledger write is held. Press **Approve** and it finishes. A second approval is refused (HTTP 409).
3. Pick **Hostile text in an order note** and Run. The order note tries to steer the agent. The result is blocked, nothing is written, and the run goes to a human.
4. Pick **Crash mid-run, then resume** and Run. The process dies right after the ledger write. Press **Restart the process and resume**: the second write is suppressed and the ledger holds one entry.
5. Pick **Ledger drift** to watch the verify-and-repair loop, then open **Eval and gate**. Run it, then use "Break a guardrail" and run again: the gate fails and names what broke.

The step chooser can be switched to a fixed policy with no model. If the shared free model is busy or offline the trace says so and the policy answers; the model is never silently replaced.

## Why it is built this way

Free-roaming agents are the wrong tool for moving money and orders. Here the model has one narrow job (ordering steps that do not depend on each other, and drafting one sentence for the customer) and everything it says is checked. The interesting parts are the guardrails, so each one has a regression test and a switch to turn it off and watch the gate fail.

## Run locally

```bash
cd projects/deterministic-workflow-agent
pip install -e ".[dev]"
uvicorn workflow_agent.api:app --port 8080     # set LLM_GATEWAY_URL to use a model
pytest -q
python -m workflow_agent.evals                  # exits 1 below the gate
python -m workflow_agent.evals --disable approval_gate
```

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).

## Technical details

- **Stack:** Python 3.11, FastAPI, Server-Sent Events for the live trace, SQLite journal (in memory on the demo host), a single static page. Stdlib client for the shared LLM gateway. The journal is plain SQL and maps directly onto Postgres.
- **Process engine** (`engine.py`): a step catalogue with explicit prerequisites (`steps.py`). `allowed_steps` is computed from journal state; a step the model proposes that is not in that set is rejected and the policy default runs. With one allowed step, code runs it without asking.
- **Guardrails** (`guardrails.py`, `engine.py`): JSON-schema subset for tool arguments and the order record; a regex scanner over every string in every tool result (override phrases, state forgery, money movement, links, fake role tags); an approval gate on risky effects enforced twice (engine and executor); at most two verify-and-repair rounds before a human is paged.
- **Transactional behaviour:** effects are keyed by idempotency key in a unique-key table. A step is journaled only after its effect, so a crash between the two re-runs the step on resume and the duplicate write is suppressed. The run digest (steps, ledger rows, invoice) is identical to an uncrashed run; a test asserts it.
- **Model use:** `chooser.py` builds a short prompt from structured facts only (never free text from tools). Replies are parsed for a known step name; unusable or illegal answers are logged as `choice_rejected`. Gateway tier and model are shown in the trace. Gateway offline tier or errors fall back to the policy.
- **Eval** (`evals.py`): 13 behaviours on the fixed policy with scripted choosers for adversarial cases. Each behaviour names the guardrail that protects it; disabling any guardrail fails at least one row (tested for all six).
- **API:** `GET /health`, `GET /api/scenarios`, `POST /api/runs`, `GET /api/runs/{id}` (ordered trace), `GET /api/runs/{id}/stream`, `POST /api/runs/{id}/decide`, `POST /api/runs/{id}/resume`, `GET /api/eval?disable=`.
- **Limits:** the ERP, stock, credit and ledger are in-process simulations; one process, no queue; the model is small and its role is deliberately small.
- **Deploy:** Dockerfile, non-root, `$PORT`, read-only root filesystem, SQLite in memory; 256 MB; `oracle.conf`.
