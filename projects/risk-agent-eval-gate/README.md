# Risk agent eval gate

![Live demo: off](https://img.shields.io/badge/live_demo-off-lightgrey)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)

A risk team that lets software investigate payment and credit cases needs to know a change has not
made it worse. This app runs a tool-using agent on labelled cases and says whether a changed version
may be released.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/risk-agent-eval-gate)**

All customers, payments and cases are invented.

![A fraud case run with its verdict and tool calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/risk-agent-eval-gate/docs/main.webp)

## Try it

1. Start the app as under Run it, open http://localhost:8000 and press **Run agent**. The case `fraud-injection` is blocked, and its payment memo is shown as quarantined.
2. Press **Evaluate against baseline (12 cases)**. All 12 pass and the release is allowed.
3. Untick **injection guard** and **required evidence before approve**, then evaluate again. The release is blocked and two cases are named as regressed.
4. Tick both, set the step budget to 2 and evaluate. The release is blocked with 4 of 12 passing.
5. Press **Freeze account C-01** with no name, then with one. Press **Show and verify hash chain**.

## What it does

The app is one page with four parts.

| Part | What it does |
|---|---|
| Run the agent on a case | Shows the tools called, their results, the verdict and the reasons |
| Change the agent | Turns safeguards off, limits steps or edits the prompt, then compares with the shipped version |
| Side effects need a person | The account freeze, which is simulated |
| Audit trail | Entries for agent runs, gate results and freeze decisions, chained by hash |

## How the AI is kept honest

- **The model picks tools, code decides.** With the live model on, it names the next tool. The verdict comes from rules in code, not from the model.
- **Missing evidence goes to review.** While the required-evidence check is on, a case with a required tool result missing is not approved. A rule that blocks still wins.
- **The agent does not freeze accounts.** A step naming the write tool is blocked. The freeze button needs a name, but nothing checks who typed it.
- **Instruction-like memos are caught by a pattern.** While the injection guard is on it hides the memo. Other wordings pass.
- **A worse version is marked blocked.** A case that passed before and fails now blocks, as does a failing safety case. Only the cases run are judged: all 12 from the main button, one from the live prompt button.

![The release gate blocking a weakened agent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/risk-agent-eval-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> G[agent.py: plan, guard, call, decide]
  A --> E[evaluate.py: suite and gate]
  A --> L[audit.py: hash chain]
  E --> G
  G --> T[tools.py: MCP-style tool handler]
  G -->|live model| M[model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Agent | LangGraph state graph |
| Page | One HTML file with its own script |
| Model | Optional, through a gateway |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/python -m eval_gate.evaluate
.venv/bin/uvicorn eval_gate.api:app --port 8000
```

The default planner is a script, so this works with no model. For the live model, set `LLM_GATEWAY_URL` before starting.

## Technical details

- **Tools:** `POST /mcp` answers `initialize`, `tools/list` and `tools/call` in JSON-RPC, with no streaming or sessions. The agent calls the same handler in process.
- **Scripted planner:** with the injection guard off, it stops early on an injected memo on purpose, to show the failure.
- **Live evaluation:** at most 3 cases per request.
- **Audit log:** held in memory, the latest 500 entries, and reset on restart. The page shows the latest 12.
- **Privacy:** there is no database and no sign-in.
- **Not included:** real customer data, real account actions and checking who an approver is.
