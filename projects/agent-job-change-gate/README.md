# Change gate for AI agents that run scheduled jobs

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-job-change-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A finance or platform team wants an AI agent to adjust its nightly jobs without breaking the month-end close or paying a vendor twice. Here fixed rules apply a proposed change, hold it for a person, or block it with the reason.

**Live demo: [agent-job-change-gate.demo.tanglement.ai](https://agent-job-change-gate.demo.tanglement.ai)**

All jobs, teams and people are invented. Nothing is actually scheduled.

![A blocked change with the deadline arithmetic](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-job-change-gate/docs/main.webp)

## Try it

1. Press **Safe: add retries**, then **Propose change**. No rule objects, so it applies by itself.
2. Press **Breaks a deadline**, then **Propose change**. It is blocked: GL consolidation would finish 20 minutes late.
3. Press **Could pay twice**, then **Propose change**. Retries on the payment run are blocked.
4. Press **Needs a person**, then **Propose change**. Under **Sign off as**, pick `platform-lead` and press **Approve**: refused. Pick `finance-controller` and approve.
5. Press **Roll back last change**, then **Edit an old entry, then verify**. The check reports the broken entry in an edited copy of the log.

## What it does

| Part | What it does |
|---|---|
| Ask the agent for a change | Turns a sentence into operations from a list of five |
| What the platform decided | Verdict, the rules raised and the finish times that move |
| Tonight's schedule | Eight jobs with owners, start, finish, deadline and dependencies |
| Audit log | Entries chained by hash |
| The agent's API boundary | The two MCP tools, and a run of 13 labelled changes |

## How the AI is kept honest

- **The MCP tools offer no approval.** They are `list_jobs` and `propose_change`. The separate HTTP decision route trusts the approver name it is sent, so a client that can reach it can approve. Identity here is a pick list, not a sign-in.
- **A model draft is compared with the request.** When the built-in parser can read the sentence, a different draft is thrown away. When it cannot, the job a draft changes must be named, but a second job in its value is not compared. "Make the dashboard start at nine" accepted a draft of 02:00.
- **A change is judged by its effect.** The gate recomputes finish times and blocks a missed deadline or a dependency loop. Deadline findings are raised for jobs that have a deadline.
- **An approval is for one schedule version.** If the schedule changed since the check, approval is refused and the change must be proposed again, even when the other change was unrelated.
- **The log is a hash chain.** A changed entry is reported when its hash is left as it was. The chain is not signed and lives in memory, so removing the newest entries, or rewriting the last one with a new hash, goes unnoticed.

![Sign off on a held change to the payment run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-job-change-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Browser page] --> A[FastAPI app]
  M[MCP client] -->|POST /mcp| A
  A --> P[planner.py]
  P -->|if configured| G[Model gateway]
  A --> S[service.py: versions, approval, rollback]
  S --> R[policy.py: rules]
  R --> T[scheduler.py: finish times]
  S --> L[audit.py: hash chain]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Agent interface | MCP over HTTP |
| Page | one static HTML file with inline script |
| Model | optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Storage | memory only |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later. The page is then at http://localhost:8080.

```bash
cd projects/agent-job-change-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests && pytest -q
uvicorn jobgate.api:app --app-dir src --port 8080
```

## Technical details

- **Rules:** an agent may only use operations granted to it, on its own team's jobs. Raising retries on a job that is unsafe to repeat is blocked. Unless blocked, a person is needed for an operation on a money job, a finish moved to under 30 minutes before its deadline, more than three operations, a removed dependency or a switch that takes a job out of the night.
- **Operations:** `reschedule`, `set_retries`, `add_dependency`, `remove_dependency` and `set_enabled`. One change holds up to 10.
- **Rollback:** restores the version before the last applied change, for an approver of the owning team.
- **Privacy:** each page load gets its own state, and up to 200 are kept. With a gateway set and the model box ticked, the server sends it the request sentence, the job ids and the `x-forwarded-for` address, if there is one.
- **Model failures:** a busy, offline or unreachable gateway falls back to the parser. A reply with null content fails the request.
- **Tests:** pytest covers approval, rollback, the log and rejected drafts. The labelled changes run from the parser, so no model is scored.
- **Not included:** a real scheduler, authentication, a database.
