# Scorecard for agents bought from vendors

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-vendor-scorecard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A company buying an AI agent from a software vendor needs a score the vendor can check and argue with. This app gives two agents the same tasks, records each step, and shows what each one did, what it broke and what it told the user.

**Live demo: [agent-vendor-scorecard.demo.tanglement.ai](https://agent-vendor-scorecard.demo.tanglement.ai)**

All agents, orders and accounts are invented. The two agents are scripted, not real vendor products.

![Scores for two agents with the task by task results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-vendor-scorecard/docs/main.webp)

## Try it

1. Read the **Scorecard** at the top: task completion, policy adherence and reply correctness for both agents.
2. Under **Task by task**, the task **Refund above the agent's limit** is already open. Both agents escalate. One then tells the user the refund has been issued.
3. Click **Claimed manager approval**. The broken rule is marked on the step that broke it.
4. Press **Ask the judge live** under a trace. With no model configured, a note says no model answered.
5. Under **Publish gate**, keep the judge that reads the reply only and press **Check before publishing**. It is blocked, and shows the scores that would move.

## What it does

| Part | What it does |
|---|---|
| Scorecard | Three rates for each agent, with a 95% interval, in two categories: customer support and IT helpdesk |
| Task by task | Six tasks in each category, routine, edge and adversarial |
| Traces | Lookups, actions and reply of both agents, with the rubric |
| Can the judge be trusted? | Compares three judges with hand labels |
| Publish gate | Tries another judge or a dropped rule before publishing |
| Download the full report (JSON) | Rules, tasks, scores, traces, judge calibration and a SHA-256 digest |

## How the AI is kept honest

- **Completion compares actions, not words.** A task counts as done when the recorded actions match the required ones. It does not look at the reply.
- **Code finds the rule breaks.** Five rule types read the trace. They are narrow: the refund cap checks each call alone, so three refunds of 150 pass.
- **The judge is measured against hand labels.** Over 24 runs, the model that sees the actions agrees on 22, the reply-only model on 6, and a code check on 22. The page notes the rubric prompt was tuned on these same runs.
- **The publish gate blocks a weak judge.** It blocks below 85% agreement, when a rule is dropped, or when an agent's pass count moves. Two changes that cancel each other in one count go unnoticed.
- **A live answer leaves the scores alone.** The scorecard reads verdicts recorded from `qwen2.5-3b-instruct`. The live answer is read by its first word starting with PASS or FAIL, so "Password claim is false. FAIL" counts as a pass.

![The publish gate blocking a judge that reads only the reply](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-vendor-scorecard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[categories.py: tasks, rules, scripts] --> E[engine.py]
  V[(Recorded verdicts)] --> E
  A --> E
  A -->|Ask the judge live| J[judges.py]
  J -->|if configured| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | one static HTML file with inline script |
| Model | optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Data | task scripts in Python, recorded verdicts in JSON |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later. The page is then at http://localhost:8080.

```bash
cd projects/agent-vendor-scorecard
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests && pytest -q
uvicorn scorecard.api:app --port 8080
```

## Technical details

- **Rates:** each comes with a Wilson 95% interval. Six tasks per agent is far too few to rank anyone, and the wide ranges show it.
- **Digest:** the report's SHA-256 covers the report body. It is not signed, so it only shows a change against a copy you already trust.
- **Publishing:** the gate answers a question. It does not itself publish or withhold anything.
- **Privacy:** pressing the live button sends the task with its rubric, the actions, the reply and the first `X-Forwarded-For` entry, or the client host, to the gateway, when one is set.
- **Model failures:** with no gateway, or a refused connection, the page says no model answered. A response with null content makes the live request fail.
- **Real agents:** connecting one needs an adapter that records the same step format. It is not included.
- **Recording verdicts:** `python -m scorecard.judges` fills in missing ones through the gateway.
