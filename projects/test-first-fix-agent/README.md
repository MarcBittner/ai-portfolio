# Test-first bug fix agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://test-first-fix-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langgraph&logoColor=white)](https://www.langchain.com/langgraph)

In software that moves money, a plausible but wrong fix is costly. This app lets an agent
propose a fix only after a test has failed on today's code, then waits for people to approve it.

**Live demo: [test-first-fix-agent.demo.tanglement.ai](https://test-first-fix-agent.demo.tanglement.ai)**

All code, names and data in it are invented.

![A failing test, its checks and the proposed fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/test-first-fix-agent/docs/main.webp)

## Try it

1. Leave **Settlement netting** selected and press **Run agent**. The existing test passes, yet the run shows a failing test and a fix.
2. Press **Approve**. The name box changes to a second name. Press **Approve** again. The merge is simulated.
3. Choose Custody withdrawal approval and press the two Planted patch buttons. Both are blocked, with the failed check.
4. Choose Pre-trade exposure limit and press **Run agent**. It has no known bug, and the agent changes nothing.
5. Scroll down to the gate table, the run counts and the audit log.

## What it does

- **Modules.** Five small functions, each with a written rule. Four carry a planted bug.
- **Run.** Runs the existing tests, asks for a failing test and, if one holds, asks for a fix.
- **Approval.** Holds the fix, with its diff, for two names.
- **Planted patch.** Sends a bad fix through the same checks.
- **Tables.** Scores the checks, counts runs and lists the latest audit entries.

## How the AI is kept honest

- **The model proposes, code decides.** A test must fail by assertion on today's code and agree with a hand-written reference copy of the function.
- **A fix meets tests the model does not see.** A held-out sweep runs on a patch that is one function, keeps its signature and passes the screen. The limit: it checks only the cases written into it.
- **A rejected answer is shown, then replaced.** For a module with a bug, a prepared answer takes over and is labelled. With no model, the prepared answers are used.
- **Money paths ask for two names.** The same name twice is refused. The limit: there is no sign-in, so one person can type both.
- **Model code is screened before it runs.** The kept code is checked against a list of banned statements and names, and the run has time and memory limits. This is a demo guard, not a proven sandbox.

![A planted patch blocked by the held-out sweep](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/test-first-fix-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[LangGraph workflow]
  G -->|optional| M[Model gateway]
  G --> C[Acceptance checks]
  C --> S[Python subprocess]
  A --> L[Approvals and audit in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, one static page |
| Workflow | LangGraph |
| AI | A model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/test-first-fix-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m fixagent.evaluate
uvicorn fixagent.api:app --port 8080 --app-dir src
```

Open http://127.0.0.1:8080.

## Technical details

- **Checks on a fix.** It must change only the named function, keep its arguments, pass the new test and the old ones, and pass the held-out sweep.
- **Score.** The gate table runs hand-labelled good and bad tests and fixes through those rules. It is a regression check on a small set, not a benchmark.
- **Audit.** Entries are chained by hash and live in memory, the last 500. Up to 200 runs are kept.
- **Privacy.** The run counts and audit log are shared by all visitors, so do not type a real name. With the model on, the rule, the code and your network address go to the gateway.
- **Limits.** Each module here has a hand-written reference copy. On real code, a person would have to judge whether a failing test states the rule correctly.
- **Not included.** Real repositories, real merges and sign-in.
