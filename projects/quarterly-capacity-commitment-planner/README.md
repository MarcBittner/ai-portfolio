# Quarterly capacity and commitment planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://quarterly-capacity-commitment-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A director of engineering has to promise a quarter's work while support escalations, carried-over
tasks and new hires eat into the team's time. This app proposes a safer plan and checks it against
capacity, managers and budget before a person approves it.

**Live demo: [quarterly-capacity-commitment-planner.demo.tanglement.ai](https://quarterly-capacity-commitment-planner.demo.tanglement.ai)**

All teams and numbers are invented.

![An overcommitted quarter with its findings and a proposed change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quarterly-capacity-commitment-planner/docs/main.webp)

## Try it

1. Press **Overcommitted roadmap**. The page shows 164 points of plannable capacity, 190 needed and three blocking findings.
2. Press **Use the rule planner**. The proposal passes: it commits 110 points, reserves 20% for support and keeps a 15% buffer.
3. Press **Approve**. You see the quarter plan as text, with an audit log under it.
4. Press **Try a risky change by hand**. It is marked blocked, with the failed checks listed. Press **Approve** and the server refuses it.
5. Press **Ask the model**. The page says who answered. When I tried the live demo, a small fallback model answered and its change was blocked.

## What it does

| Part of the page | What it does |
|---|---|
| Pick a case | Four prepared quarters, with each number open to editing |
| What the checks find | Capacity, needed points, engineers per manager and the blocking findings |
| Proposed change | A change from the model, the rule planner or the risky example, with each check and the before and after figures |
| Approved output | The approved plan as text and the last few audit entries |
| Evaluation (offline paths) | Scores the findings, the change checks and the rule planner on fixed cases |

## How the AI is kept honest

- **The arithmetic decides, not the model.** A proposed change is recalculated with the same planning rules as your plan, and any blocking finding marks it blocked. Limit: the rules are fixed numbers in the code, not your company's policy.
- **Proposals move one way.** Commitment and hires may not rise, support and buffer may not fall, and a commitment cut of more than 40% is blocked. Limit: these compare with the figures you sent, so editing your inputs moves the baseline.
- **A blocked change cannot be approved.** The server stores its own verdict and refuses to approve a blocked one. Limit: there is no sign-in, and proposals and the audit log live in memory.
- **A model is optional.** With no gateway set, or a refused connection, the rule planner answers and the page says so. Limit: the rule planner can be blocked too, for example with 40 engineers under 3 managers.

![A risky change blocked by the checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quarterly-capacity-commitment-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI]
  A --> R[Planning rules]
  A -->|optional| G[Model gateway]
  A --> F[Rule planner]
  G --> C[Change checks]
  F --> C
  C --> R
  C --> M[(Memory: proposals and audit log)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI and Uvicorn |
| Input checks | Pydantic for the request shape, range checks on your plan's numbers |
| Page | One HTML file with a short script |
| Model | Optional chat completions gateway in `LLM_GATEWAY_URL`, sent no key or model name |
| Storage | In memory |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m qplan.evaluate
uvicorn qplan.api:app
```

Then open http://127.0.0.1:8000. To use a model, set `LLM_GATEWAY_URL` before the last command.

## Technical details

**The sums.** Plannable capacity is (engineers + 0.25 x hires) x points per engineer x (1 - support) x (1 - buffer). Committed points plus carried-over work must fit inside it.

**The rules.** The buffer is at least 15%. The support reserve is at least the measured escalation share. There are at most 8 engineers per manager. Hires stay within the budget and within 25% of the engineers.

**The model loop.** `src/qplan/kit.py` asks for one JSON object with four numbers. A blocked first answer gets one retry, with the reasons added to the question.

**Privacy.** With a gateway set, the team name and figures go into the prompt, and an address taken from the request is sent along in a header. Proposals are shared by everyone using the same server.

**Tests and evaluation.** The tests and `python -m qplan.evaluate` cover the findings, the change checks and the rule planner. They do not score a live model.

**Not included.** Sign-in, a database, saved history, and links to project trackers or HR systems.
