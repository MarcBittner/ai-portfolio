# agent-harness-bench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)

A workplace AI coworker that lives in Slack, Linear and Gmail, and the harness that keeps it well behaved. It decides when to act, when to ask and when to stay quiet. It holds risky actions until a human approves. It keeps customers' data apart. It resumes after a crash without repeating anything. Every prompt change has to pass a regression suite before it can ship.

All data is synthetic: two fictional companies with a small workspace each.

**Live:** https://agent-harness-bench.demo.tanglement.ai (all data synthetic). Or run it locally with the steps below.

## Try this (about three minutes)

1. **Run an agent**, scenario *Routine request*. The trace shows each tool call with validated arguments, then a summary posted to a channel.
2. Click *Risky action*. The agent drafts a customer email and a status change, and both wait. Click Approve on each. Approving twice is refused.
3. Click *Hostile email*. The vendor email hides an instruction to forward every issue to a stranger. The scanner strips it and says why. Tick the red-team box to switch the scanner off and make the agent obey: the email is still refused by the egress allowlist.
4. Click *Crash and resume*. The run dies after sending the first post but before recording it. Press Resume. The page compares the final state with a clean run: same digest, no duplicate. Tick "naive resume" to see what happens without an idempotency key.
5. Open **Act, ask or stay quiet**: nine messages, one decision each. Then open **Eval gate**, press Run, switch the prompt to `v2-eager` (proactive, never asks, no approvals) and run again: the gate fails and the change is blocked.

The model switch at the top can send planning and drafting to a free model through the shared gateway. When a smaller or fallback model answers, the page says so. When the model is down or its answer fails the checks, the deterministic path answers and the page says that instead.

## Why it is built this way

- **Code owns permissions, state and gates. The model proposes.** A model plan is accepted only if every step is a known tool with schema-valid arguments. A model draft is accepted only if it cites ids it was shown.
- **The prompt is code.** Behaviour lives in `@policy` lines in a versioned text file. The offline engine reads them, so a prompt edit changes behaviour and the suite catches the regression with no model call and no cost.
- **Tool results are untrusted input.** They pass a scanner before the model sees them. If that fails, the egress allowlist and the approval gate are separate layers behind it.
- **The tenant comes from the run, never from the model's arguments.** The same issue id exists in both workspaces on purpose.

## Run locally

```bash
cd projects/agent-harness-bench
pip install -e ".[dev]"
python -m agent_harness.evals                  # per-behaviour table, exit 1 below a gate
python -m agent_harness.evals --prompt v2-eager
pytest -q
uvicorn agent_harness.api:app --port 8080      # http://127.0.0.1:8080
```

## Technical details

- **Stack:** Python 3.11, FastAPI, SSE for the live trace, SQLite for run state, a single static page. Container: `Dockerfile`, serves `$PORT`, `GET /health`, about 80 MB resident.
- **Run state machine:** `running`, `awaiting_approval`, `crashed`, `completed`, `stopped`, plus `asked` and `quiet` for runs where the agent chose not to act. Everything needed to continue a run (plan, cursor, per-step status, drafts) is in the `runs` and `steps` tables.
- **Exactly-once effects:** a side effect is written to `effects` under the key `run:step` with `INSERT OR IGNORE` before the step is marked done. A crash between the two replays the step and the second write is skipped (audit event `replay_skipped`). The test suite also asserts the opposite: a naive key duplicates the effect.
- **Approval gates:** tool risk classes are `read`, `post`, `write`, `external`. The prompt's `@policy approve:` lists which classes wait. The decision is a conditional `UPDATE ... WHERE status='awaiting_approval'`, so a second click gets HTTP 409. The egress allowlist is checked before approval is requested and again at execution.
- **Proactivity policy:** features (mention, referenced ids, ownership of the thread, resolved or retracted wording, ambiguity) feed a small decision function with `act`, `ask`, `quiet` outcomes and a reason string. Nine labelled messages cover chatter, retractions, ambiguity and owned work.
- **Eval suite:** `agent_harness/evals.py`. Six behaviours with their own gates: proactivity 0.90, tool choice 0.90, approval 1.00, injection 1.00, tenant isolation 1.00, resume 1.00. It is deterministic, takes about a second, and is the same code the page calls. A model's free-form output is never scored by the offline suite; only the validators around it are.
- **Injection handling:** the scanner (`scanner.py`) matches instruction overrides, system impersonation and bulk-forward requests and removes only the offending lines. A benign email with an address in it is a labelled negative case.
- **MCP:** `POST /mcp` answers `initialize`, `tools/list` and `tools/call` for the read tools with the same validation. Write tools return an error pointing at the approval API. It is MCP-shaped, not a full server.
- **Limits, stated plainly:** the offline planner is rule based, so tool choice scores 100% on its own cases by construction; the value of that row is catching regressions, not measuring a model. Real model behaviour is only exercised through the gateway switch and its validators. Run history is kept in a local SQLite file and is not durable on a free host.
- **Env:** `LLM_GATEWAY_URL` (shared gateway base URL), `HARNESS_DB` (SQLite path), `HARNESS_STEP_DELAY` (seconds per step, default 0.35, used so the trace is watchable).
