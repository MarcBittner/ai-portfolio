# Test a change to a shared coding agent before everyone gets it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://coding-agent-change-evals.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When many engineers share one AI coding setup, a small edit to it reaches all of them.
This app runs the same repository tasks before and after a proposed edit and answers
ship, hold or block.

**Live demo: [coding-agent-change-evals.demo.tanglement.ai](https://coding-agent-change-evals.demo.tanglement.ai)**

The repository, the tasks and the proposed changes are invented. The agent behind the verdicts is a script, not a model, so these numbers show how the measurement works.

![A proposed change blocked because two kinds of work got worse](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coding-agent-change-evals/docs/main.webp)

## Try it

1. The page opens on **Trim AGENTS.md to save tokens** with the verdict **BLOCK**: house conventions and data migrations fell.
2. Under "By task", click the row T08. Today's run passes and the changed run fails, with the context, tool calls, patch and hidden tests of each side.
3. Press **Load rules by path and run tests before done** (**SHIP**, with 22% more tokens), then **Remove the protected-path hook** (**BLOCK**, protected files were changed), then **Raise the context budget a little** (**HOLD**).
4. Press **Check the gate**. It compares today's setup with itself 40 times: 38 answers are hold and 2 are false blocks.
5. Pick a task and press **Ask the model**. A real model writes the fix without and with the team rule, and both are graded.

## What it does

| Part | What it does |
|---|---|
| Proposed changes | Four edits to the setup, each with a verdict and its reasons |
| By kind of work | Pass rate before and after for four kinds of work |
| By task | The same for 12 tasks, and one run of each side on a click |
| Ask a real model | Grades a model's one-line fix on the same hidden tests |
| Check the gate | Counts false alarms from comparing a setup with itself |

## How the AI is kept honest

- **A model's fix runs in a small interpreter, not in Python's eval.** It accepts one expression made of a short list of operations and functions. The limit: it can only grade tasks that fit in one expression.
- **An average does not hide a damaged kind of work.** One kind blocks the change when it drops more than 10 points and its 95% range is below zero. The limit: this rule misses a smaller or unclear drop. A separate rule blocks when the overall pass rate clearly falls.
- **A higher score alone does not ship a change.** It needs the whole 95% range above zero, or 15% fewer tokens with about the same quality, and no block. The limit: the range covers these tasks only, not other work.

![A change that ships, with its higher token cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coding-agent-change-evals/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> C[Paired comparison] --> H[Scripted agent run]
  H --> G[Grader] --> I[Restricted interpreter]
  C --> V[Ship, hold or block]
  A --> M[Model gateway] --> G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Grader | A restricted interpreter built on Python's `ast` |
| Page | One static HTML file, no build step |
| Model | A chat completions endpoint, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn change_evals.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to the endpoint's base address, without `/v1/chat/completions`, to turn on the live model.

## Technical details

- **Tasks:** 12, three of each kind: house conventions, bug fixes, data migrations, CI and deploy.
- **Runs:** 30 per task per side. The context budget change uses 5.
- **Intervals:** normal approximation on the pass differences between runs of the two sides.
- **Tokens:** an estimate from fixed sizes for each context item, multiplied by one less than the number of tool calls.
- **Protected files:** the guard is part of the script. One kind of breach is modelled, an edit to the CI file, and no real file is touched.
- **Privacy:** asking the model sends the task to the endpoint. It also sends a short visitor id, hashed from the forwarding header or else your address.
- **Data:** the app stores nothing on disk.
- **Not included:** a real repository, real tool execution, sign-in.
