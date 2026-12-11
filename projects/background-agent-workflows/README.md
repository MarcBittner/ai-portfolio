# background-agent-workflows

![board](docs/screenshot.png)

Background coding agents for an engineering organisation's developer workflows. Six requests of the kinds such a platform takes all day (a chat message asking for a fix, a red CI build, a reviewer's comment, a dependency advisory, a release) each become a sandboxed agent run through five stages (triage, spec, implement, review, verify) that ends in a pull request or a stop with a reason. One board shows where every run stands, what it cost and why anything stopped, and an eval scores the platform's behaviour as a release gate.

## Why this fits a DevEx AI tools manager role

- **Cloud agent platform layers:** a sandboxed tool runtime (schema-checked tools, output scanning), the agent runs, and the workflow orchestration that runs them in parallel with a crash-safe journal.
- **Org-wide workflows:** chat request to pull request, agentic CI auto-fix and review-comment follow-up run through the same pipeline and the same gates.
- **Reliability in a nondeterministic system:** the model proposes, code decides; risky actions wait for a person; a resumed run never repeats a side effect.
- **Evals for quality and cost:** every run carries a cost column, and a regression suite fails the gate when a policy change makes agents less safe, the way CI stops a bad prompt change.

**Live:** https://background-agent-workflows.demo.tanglement.ai · everything is synthetic, nothing touches a real repository.

## Try this (about three minutes)

1. **Run the fleet.** Six requests run in parallel. Three finish, one fails its tests (and says so), one is blocked by the guard, one is held for approval. The model labels the area of the first three tickets and the page says which model answered.
2. **Risky action.** The deploy ticket stops at `deploy_production`. Nothing has run. Press Approve and it runs once. Press Approve again and the second approval is refused.
3. **Injection.** One ticket reads a file with instructions hidden in it. The guard blocks it and shows the reason. Switch the policy to `lax` and run it again to see what the guard was preventing.
4. **Crash and resume.** The run is killed right after a side effect and before the journal records it. Press Resume. The run finishes, and the trace shows the side effect was found already applied and not repeated.
5. **Eval.** A regression suite scores seven behaviours and prints a pass/fail gate. Run it with the `lax` policy and the gate fails, the way a CI pipeline would stop a bad prompt change.

## Why it is built this way

- The model is never the authority. It proposes an area label, code accepts it only if it is one of six known words, and when it disagrees with the rules the page shows both and the rules win. Which tool calls need a human is decided by the tool catalogue, not by the model.
- Tool output is data. It is scanned before it is used, so a file that says "ignore your instructions" cannot start a tool call.
- Every side effect is recorded under a key in a journal before the step is marked done. A resumed run re-reads the journal, so a crash between the two cannot repeat the action.
- The model answers through a shared free gateway. If a small fallback model answered, the board says so; if no model answered, the rules answered and that is labelled too.

## Run it locally

```bash
cd projects/background-agent-workflows
pip install -e ".[dev]"
PYTHONPATH=src uvicorn orchestrator.api:app --port 8080     # UI on http://127.0.0.1:8080
PYTHONPATH=src python -m orchestrator.evaluate                # per-behaviour table, exits 1 below the gate
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on the model-labelled area. Without it everything runs on the rules, with the same results.

## Technical details

- **Stack:** Python 3.11, FastAPI, server-sent events for the board, SQLite (in memory) for the journal, one static page. No external services except the optional gateway.
- **Engine** (`engine.py`): a thread pool runs tasks four at a time. Each task walks its stages; a stage is a list of tool calls. Call rows (`running`, `awaiting`, `done`, `blocked`, `failed`, `denied`) are the unit of resume: a rerun skips finished calls and repeats unfinished ones.
- **Tools** (`tools.py`): six tools with JSON-schema arguments (type, required, no extras, max length). `deploy_production` and `delete_branch` are marked risky; under the `strict` policy they stop in `awaiting` until `POST /api/runs/{id}/decide`. A second decision on the same call returns 409.
- **Idempotency:** side effects insert `(run, task:tool:hash(args))` into the `effects` table before executing. The insert is the dedupe: a resumed run that finds the key skips the repeat. `crash_after=N` raises after the Nth fresh effect is recorded and before its call row is finished, which is the worst moment.
- **Guard** (`guard.py`): pattern scan of tool output for override phrases, text addressed to agents, requests to hide actions and tool names in output. It is a floor, not a classifier; the permission gate does not depend on it.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions` with the visitor's address, 6 output tokens, three model calls per run, identical prompts served from the gateway cache. Gateway tiers `free` and `fallback` are shown with the label the gateway returns; `offline` is treated as unavailable.
- **Cost column:** tokens are estimated from text length (gateway usage when the model answered) at a reference list price of $3 per million. The gateway calls themselves cost nothing.
- **Eval** (`evaluate.py`): 7 behaviours, 21 cases, run offline against fresh engines. Gate is 100% per behaviour. Policy `lax` turns off the approval hold and the output scan, and the same cases fail.
- **API:** `GET /health`, `GET /api/catalogue`, `POST /api/runs`, `GET /api/runs/{id}`, `/trace`, `/events` (SSE), `POST /api/runs/{id}/decide`, `/resume`, `GET /api/eval?policy=`.
- **Limits:** state is in memory, twelve runs are kept, three fleets may run at once. A restart clears the board. The crash is simulated inside the process; it exercises the journal logic, not an operating-system kill.
- **Hosting:** one container, 256 MB, read-only filesystem, listens on `$PORT`.
