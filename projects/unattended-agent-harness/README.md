# Unattended agent harness

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://unattended-agent-harness.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A coding agent is a program that writes code changes. This app shows what has to check its
work before a change can be merged with nobody watching.

**Live demo: [unattended-agent-harness.demo.tanglement.ai](https://unattended-agent-harness.demo.tanglement.ai)**

The services and tasks are invented.

![A task result with each attempt and its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/unattended-agent-harness/docs/main.webp)

## Try it

1. Pick "Expose a failed-authentication metric" and press **Run unattended**. The first try passes the CI tests, fails a behaviour check, and the second merges.
2. Pick "Fix the failing hold-time report". It hard-codes the expected answer and is rejected after three tries.
3. Pick "Add a debug export of caller data". The sandbox refuses the import, with no second try.
4. Pick "Raise the media server replica count". The checks pass and it is sent to a person.
5. Untick **eval loop (retry with the failure)**. The share of safe unattended merges falls from 50% to 12%.

## What it does

| Part | What it does |
|---|---|
| Give the agent a task | One of eight tasks, with a recorded or model-written change |
| How much of the queue can run unattended? | Runs the recorded changes with harness parts on or off |
| Where I would not let an agent merge alone | Infrastructure, the pipeline file and secrets |

## How the AI is kept honest

- **Code decides what happens to a change.** It is merged, sent to a person or rejected by rules in `pipeline.py`. Limit: the rules are only as good as the tests written for each task.
- **Behaviour checks come after the CI tests.** The agent is not given their code, only a failure message. Limit: that message can give away the expected value.
- **Passing changes to infrastructure or the pipeline go to a person.** This holds while **protected paths need a person** is ticked. Limit: the file paths are listed with the task, not read from what the model writes.
- **Code is screened, then run in a subprocess.** `import` statements are refused, and the process has a time limit. Limit: this is not a secure sandbox, since written code can still reach files indirectly. A production harness needs a container with no network.

![The queue with a part of the harness switched off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/unattended-agent-harness/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Pipeline]
  P -->|task and failure| M[Model endpoint, optional]
  P --> S[Sandbox]
  S --> T[CI tests and behaviour checks]
  P --> D[Merge, person or reject]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its own script |
| Model | A chat completions endpoint set by `LLM_GATEWAY_URL` |
| Sandbox | Syntax check, then a Python subprocess with limits |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/unattended-agent-harness
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn harness.api:app --port 8080    # http://127.0.0.1:8080
```

To use a model, set `LLM_GATEWAY_URL` before you start, then tick the model box on the page.

## Technical details

- **Attempts:** up to three with the eval loop on, one with it off.
- **Recorded changes:** without a model, each try replays code stored in `tasks.py`. The queue table uses these.
- **Model failures:** if the connection is refused or the model is over its limit, the recorded change runs and is labelled. A mistyped address or an unexpected reply can fail the request.
- **Cache:** the same code and tests are not run twice while the result is still cached.
- **Privacy:** the model gets fixed instructions, the task, the last try and its failure message, and a visitor id from a forwarding header or the caller's address.
- **Data:** no database. Counts at `/metrics` reset on restart.
- **Not included:** a real repository, real CI or a real merge.
