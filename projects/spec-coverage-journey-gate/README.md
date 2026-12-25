# A gate for code written by an agent

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

For a team that lets coding agents write changes and still has to decide what ships. A written task
for a small driver compliance app goes in, the agent writes tests and code, and five checks give a
verdict.

No live demo runs now. Run it on your own machine with the steps below.

All drivers, tasks and code are invented.

![The main screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spec-coverage-journey-gate/docs/main.webp)

## Try it

Start the app as shown under Run it, then open http://localhost:8080.

1. Leave the medical certificate task selected and press **Run the agent**. You see the checks, the screens the change produces, and its tests and code.
2. Press **Rule fixed, screen forgotten**. The change is refused: the user journey check fails.
3. Press **Only the happy path tested**, then **Off by one on the last day**. Coverage catches the first, and hidden boundary checks catch the second.
4. Read **Where to add tests first**, which ranks each area by risk and missing coverage.
5. Press **Run the gate's own tests** to see each prepared change judged.

## What it does

| Check | How it looks |
|---|---|
| New test fails first | Runs the new tests against today's code |
| New tests pass | Runs the test functions against the new code |
| Line coverage | Counts the lines that ran |
| User journey | Compares the screen for sample drivers |
| Hidden boundary checks | Runs a fixed set of tests kept apart from the agent's |

## How the AI is kept honest

- **Code gives the verdict.** No model is asked whether a change passes. The model's tests run beside its code, so a test that redefines `screen` can fool the journey check.
- **The retry does not see the hidden checks.** When the hidden boundary checks are the single failure, the reason says only that a boundary is wrong.
- **The page says who wrote each change.** It shows the gateway's label on a model reply, or a general one, and marks the prepared answer as not a model.
- **Visitors do not send code.** The page offers fixed tasks and prepared changes.

![The page after steps of Try it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spec-coverage-journey-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> G[Agent loop]
  G -.->|task and rules| M[Language model gateway]
  G --> C[Gate with five checks]
  C --> S[Separate Python process]
  F[AGENTS.md rules file] --> G
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, pydantic, uvicorn |
| Checks | Plain Python, with line coverage through `sys.settrace` |
| Page | One static HTML file |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
pytest
python -m specgate.evaluate
uvicorn specgate.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to the base address, without `/v1`, of an OpenAI-compatible gateway that needs no model name or key. Without it the prepared answers run.

## Technical details

- **Data:** three tasks, each with today's code, a good change and prepared bad ones, in `tasks.py`.
- **Journey:** the check renders the screen's values into HTML and compares them. It does not drive a browser.
- **Coverage:** line coverage, not branch coverage.
- **Gate tests:** `python -m specgate.evaluate` exits 1 if a prepared change gets the wrong verdict.
- **Not included:** sign-in, a real repository, merging and a container for each run.
