# From agent failures to tests that block bad releases

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-trace-eval-demo.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A team running a support agent needs to know which mistakes repeat and whether the next
version brings them back. This app groups failed requests by cause, adds them to the test
set, and blocks a version that gets one kind of request worse.

**Live demo: [agent-trace-eval-demo.demo.tanglement.ai](https://agent-trace-eval-demo.demo.tanglement.ai)**

All customers and requests are invented, and the agent is scripted code rather than a model.

![Failing traces with the steps of one request and the check that failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-trace-eval-demo/docs/main.webp)

## Try it

1. Under Production traces, click a failing row. You see each step, its time, and the check that failed with the reason.
2. Under Failure patterns, press **Turn into eval case** on each group. The cases join the test set. If another visitor did this first, the buttons read In eval set.
3. Under Eval and regression gate, pick v1-prod and press **Run eval**, then v2-fixed. The first passes fewer cases; the second passes them all.
4. Pick v3-lite and press **Run eval**. It is cheaper and faster, and the gate blocks it because account_change fell from 100% to 0%.
5. Pick length-judge in the Judge box and press **Run eval**. It is refused for agreeing too little with the labels.

## What it does

| Part | What it does |
|---|---|
| Production traces | Requests handled by the shipped agent, filtered by kind or failure |
| Failure patterns | Failed requests grouped by cause, with a button to add them as tests |
| Eval and regression gate | Scores a version, compares each kind of request, keeps a list of runs |
| Judge audit | Shows how well a judge agrees with the labels |
| Send your own traces | Example code only; the app does not take in traces |

## How the AI is kept honest

- **Code decides pass or fail.** Four fixed checks read each trace: order of steps, facts backed by a tool result, hand-off to a person, and call and time budget. Limit: they cover only these kinds of mistake.
- **A model only explains.** **Explain with a model** asks for a short cause, and labels a shown answer with its tier. Limit: the off-topic filter is crude, so a wrong explanation that reuses the right words is shown.
- **The gate reads each kind of request.** A drop of more than five points in one kind blocks the version, even if the total rose. Limit: the baseline is v1-prod, not the last version you ran.
- **A judge is checked before it scores.** It must reach 85% agreement and kappa 0.70 on 24 labelled traces. Limit: the labels are made in code to stand in for reviewers, with two flipped on purpose.
- **A stored run can be replayed.** **Re-run & compare** runs the same cases again and compares the results. Limit: the agents are deterministic, so a real model would not repeat this closely.

![A blocked run showing which kind of request fell](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-trace-eval-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Scripted agent versions] --> T[Traces]
  T --> S[Four checks]
  S --> P[Failure patterns]
  P --> R[(SQLite cases and runs)]
  R --> G[Regression gate]
  P -.->|on request| M[Model explanation]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic |
| Store | SQLite |
| Model | Optional, behind `LLM_GATEWAY_URL`, for explanations only |
| Page | One static HTML file |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The app is at http://localhost:8080. The `trace-eval` line exits with code 1 because the version is blocked.

```bash
cd projects/agent-trace-eval-demo
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
trace-eval --candidate v3-lite
uvicorn trace_eval.api:app --port 8080
```

## Technical details

- **Data:** 72 requests in four kinds: order status, refund, account change and escalation. Fixed rules decide which request triggers which agent bug.
- **Versions:** v1-prod has four planted bugs, v2-fixed repairs them, and v3-lite repairs them but skips the identity check.
- **Traces:** each step records its kind, name and time, and tool steps add arguments, result and error. Cost comes from a fixed rate for each model size.
- **Shared state:** the test set and run list are one copy for all visitors and are rebuilt when the app starts.
- **Command line:** `trace-eval` runs the gate and returns 1 when it blocks and 2 when the judge is refused, so a build can stop on it.
- **Not included:** taking in real traces, sign-in, and a model as judge.
