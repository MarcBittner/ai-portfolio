# AI-assisted delivery governance board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-delivery-governance-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineering leader has to decide how fast each program may adopt AI-assisted coding without
losing control of quality and security. This app takes a program's current numbers, proposes
rollout settings, and checks them against written rules before they can be approved.

**Live demo: [ai-delivery-governance-board.demo.tanglement.ai](https://ai-delivery-governance-board.demo.tanglement.ai)**

All programs and numbers are invented.

![The findings for one program with a proposed change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-delivery-governance-board/docs/main.webp)

## Try it

1. Press **Billing modernization, rolling out too fast**. The page shows the projected lead time and four blocking findings.
2. Press **Use the rule planner**. It proposes a lower AI share, a blocking scan where the share needs one and enough QA budget, with each check and the numbers before and after. **Ask the model** asks a model instead, and the page says which one answered.
3. Press **Approve** on a passing proposal. You get the settings as a short policy file and a line in the audit log. Nothing is applied to a real pipeline.
4. Press **Try a risky change by hand**. It is blocked, and **Approve** returns an error.
5. Try the other three programs, then press **Run evaluation**.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Four programs, with every number editable; **Analyze** checks your edits |
| What the checks find | Projected lead time, AI share, coverage and each broken rule |
| Proposed change | Settings from a model, the rule planner or a fixed risky example, each with its checks |
| Approved output | The policy settings and the last five audit entries |
| Evaluation | Runs labelled cases through the code paths that need no model |

The settings in a proposal are the AI-written share, the level of human review, the security scan gate and the QA share of budget.

## How the AI is kept honest

- **Rules decide, the model only proposes values.** A reply must hold a JSON object with the four settings in allowed ranges. Its proposal is then checked like a typed one. A first reply that is blocked or unreadable gets one more try.
- **A change that loosens review or the scan is blocked.** It also cannot raise the AI share by more than 25 points in a quarter. Both are compared with the numbers sent in the request, so they are only as true as that baseline.
- **A blocked proposal is refused at approval.** The button is shown for it too, but the server refuses a blocked proposal that it still holds and lists the failed checks. There is no sign-in, so anyone who can open the page can approve a passing one.
- **The rule planner stands in for a missing model.** It answers when no gateway is set, nothing is listening there, it returns an HTTP error or says it has no model, or the last reply's text holds no usable settings. Some malformed replies give a server error instead.

![A risky change blocked, with each failed check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-delivery-governance-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> N[Findings from the rules]
  A --> M[Model gateway]
  A --> P[Rule planner]
  M --> J[Checks on the proposal]
  P --> J
  J --> V[Approval and audit log]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | In memory, no database |
| AI | Optional, a chat completions gateway reached without a key or a model name |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later. Set `LLM_GATEWAY_URL` to use a model.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/python -m dgov.evaluate
.venv/bin/uvicorn dgov.api:app --port 8000
```

## Technical details

- **The rules:** AI-written share at most 70%, or 20% when test coverage is under 60%. Above 30%, every AI-written change needs human review. Above 20%, the security scan must block. QA takes 15% to 30% of budget.
- **Lead time:** today's lead time, cut by 0.4 of the AI share, plus 10% when every change is reviewed. It is a planning estimate, not a measurement.
- **Privacy:** proposals and the audit log live in memory and are lost on restart. A model request carries the program name, its settings and coverage, the engineer count, the findings and the visitor's network address.
- **Limits:** the server keeps the last 200 proposals and 50 audit entries. `LLM_TIMEOUT` sets how long to wait on a silent model gateway, 60 seconds by default.
- **Evaluation:** covers the findings, the guard checks and the rule planner. It does not score the model.
- **Not included:** sign-in, a real pipeline, and the executive exception that the 70% finding mentions.
