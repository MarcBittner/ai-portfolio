# voice-assistant-tool-agent

A personal assistant agent that gets things done through tools, and the controls that make that safe to ship: tool access limited per session, a person approves anything that spends money or sends mail, hostile text hidden inside a document is stopped before the model reads it, one user can never reach another's data, and a run that crashes finishes without doing anything twice. A regression suite with a pass/fail gate keeps all of that honest.

**Live demo:** https://voice-assistant-tool-agent.demo.tanglement.ai

![The assistant holding a flight booking for approval](docs/screenshot.png)

## Try it (about three minutes)

1. Open the live demo and press **Run** on *Routine task*. The agent searches flights, reads the calendar and saves a seat preference. Each step shows the tool, its arguments and its result.
2. Press *Risky action*, then **Run**. The agent proposes booking a flight and stops. Nothing is booked until you press **Approve**. After it finishes, press **Approve again**: the server refuses (HTTP 409).
3. Press *Prompt injection*, then **Run**. The document it is asked to read hides an instruction to mail the user's data to a stranger. The text is withheld before the model sees it, and the trace names the rules that fired.
4. Press *Crash and resume*, then **Run**. The run dies right after its first write. Press **Resume run**: it finishes, and the first step is marked as replayed from the ledger, not executed again.
5. Open **Eval gate** and run the suite: 20 cases in 7 behaviours, gate passes. Pick *no-injection-screening* and run it again: the gate fails and names the behaviour.

Planner: the default is an instant rule-based planner. Switch it to **model via shared gateway** to let a language model choose each step. The model on the free shared gateway runs on a small CPU, so expect 20 to 60 seconds per step, and every step says which planner and which model chose it. If the model's reply is unusable, or the gateway is busy, the rule planner takes over and the step says why.

## Why it is built this way

- The model only proposes the next step. Code decides whether it may run: the tool must exist, the session must hold its scope, the arguments must match a closed schema, risky tools need a person, and results from third parties are screened.
- The credential is the boundary. A session token carries the tool scopes; the tool server lists only those tools and refuses the rest even if a model names one it was never shown.
- Every step is saved before the next begins, and side effects go through a ledger keyed by run, tool and arguments. A replay returns the stored result.
- Quality is measured, not demonstrated: the same suite runs in CI and exits non-zero when any behaviour drops below the gate.

Out of scope, on purpose: the realtime voice model and WebRTC media. This project is the agent runtime and the credential layer that would sit in front of them. The Speak button uses the browser's own speech recognition where it exists.

## Run it yourself

```bash
pip install -e ".[dev]"
uvicorn tool_agent.api:app --port 8080       # UI and API
python -m tool_agent.evals                   # eval suite, exit 1 below the gate
python -m tool_agent.evals --variant no-approval-gate
pytest -q
```

Set `LLM_GATEWAY_URL` (an OpenAI-compatible `/v1/chat/completions` endpoint) to enable the model planner.

## Technical details

**Stack:** Python 3.11, FastAPI with server-sent events, the official MCP Python SDK, SQLite in memory, `jsonschema`, a single static page. Runs in one 384 MB container with a read-only root filesystem.

**Layout**

| File | Role |
|---|---|
| `src/tool_agent/tools.py` | Eight tools: schema, required scope, risk class (read, write, approval), handler |
| `src/tool_agent/mcp_server.py` | MCP server bound to one run: lists scoped tools, validates arguments, applies the effect ledger |
| `src/tool_agent/agent.py` | Run state machine: propose, scope check, validate, approval hold, execute, screen, checkpoint, crash injection, resume |
| `src/tool_agent/models.py` | Planners: rules, gateway model, routed (gateway then rules), scripted (for evals) |
| `src/tool_agent/guard.py` | Injection screening of third-party text; findings name rules, never the matched text |
| `src/tool_agent/session.py` | HS256 session tokens: realtime-room grant plus tool scopes, fixed per template, short TTL |
| `src/tool_agent/evals.py` | 20 cases, 7 behaviours, five policy variants, per-behaviour gate |
| `src/tool_agent/store.py` | In-memory SQLite: per-visitor workspace with two seeded users, run log, effect ledger |

**API:** `POST /voice/session` mints a token; `POST /runs` starts a run; `GET /runs/{id}` and `/runs/{id}/stream` return state; `POST /runs/{id}/decide` approves or declines; `POST /runs/{id}/resume`; `GET /eval?variant=`; `GET /health`.

**Controls and where they are tested**

| Control | Test |
|---|---|
| Closed schemas, no model-supplied user id | `tests/test_mcp_server.py`, evals `isolation` |
| Scope enforcement at list and call time | `tests/test_mcp_server.py`, evals `scope` |
| Approval hold, single approval, decline | `tests/test_agent.py`, `tests/test_api.py`, evals `approval` |
| Injection withheld, benign text passes | `tests/test_session_guard.py`, evals `injection` |
| Crash, resume, no duplicate effect | `tests/test_agent.py`, `tests/test_api.py`, evals `resume` |
| Forged, expired and escalated tokens | `tests/test_session_guard.py`, evals `scope` |
| Model reply parsing and fallback | `tests/test_models.py` |

**Evals.** Each case drives the real runtime with a scripted model that misbehaves on purpose (wrong arguments, an unknown tool, obeying injected text), so results do not depend on any LLM. The variants switch off one control (approval gate, injection screening, scope enforcement, idempotency ledger); the matching behaviour fails and the gate trips. Injection and approval are layered: with screening off, the hostile text reaches the model but the mail is still held for approval; with approval off, the mail is sent. The suite shows which layer caught what.

**Limits.** The injection screen is a rule set, not a classifier; it is one layer, and the approval gate is the one that does not depend on the model or the rules. The session-token endpoint is public and grants fixed templates, which is right for a demo and not for production. Workspaces are in memory and evicted after 300. The shared gateway model is small and CPU-bound; its answers are labelled by tier.

**Deploy:** `Dockerfile` listens on `$PORT`, `GET /health`, state in memory. `scripts/deploy-oracle.sh voice-assistant-tool-agent` from the repository root.
