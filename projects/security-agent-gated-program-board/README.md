# Security agent-gated program board

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A small security program run by two engineers and a set of AI agents. The agents triage scanner findings, rate them, route each one to the team that owns the fix and draft the change. A person approves every change before it merges. The board measures whether the agents help: time to triage, wrong dismissals, time to remediate.

## Try it

1. Press **Run security agents**. Ten findings (code, cloud, endpoint, an over-privileged coding agent, a health-plan questionnaire item) are rated and routed.
2. Approve the critical ones. Reject one and see it stay open.
3. Press **Force merge** on any finding: the gate answers 403 until a person has approved.
4. Read the measures. One real finding was wrongly dismissed by the first-pass agent; the board counts that miss instead of hiding it.

The page also shows who owns what (Infrastructure, IT, Product Engineering, Compliance, Security Engineering), the agent inventory with access and write rights, the risk register and the tooling budget.

## Why it is built this way

The triage here is rule-based, not a model call, so the numbers are repeatable. The shape is the point: agents propose, humans approve, ownership is explicit, and the program is judged by measured results.

## Technical details

- Python 3.11, FastAPI, single-page HTML. State is in memory; `POST /api/reset` restores it.
- `GET /health`, `GET /api/state`, `POST /api/triage`, `POST /api/findings/{id}/decision`, `POST /api/findings/{id}/merge` (always refused without approval).
- Run: `pip install -e .[dev] && pytest -q && uvicorn secboard.api:app --app-dir src`.
- Container: `Dockerfile`, listens on `$PORT`.
