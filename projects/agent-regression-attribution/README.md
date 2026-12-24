# Finding out which change made an AI agent worse

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-regression-attribution.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team says the agent got worse, and nobody can tell whether it was the model, the instructions,
a tool or a busy system. This demo turns the complaint into a measured comparison, then undoes
one change at a time to see which one mattered.

**Live demo: [agent-regression-attribution.demo.tanglement.ai](https://agent-regression-attribution.demo.tanglement.ai)**

The data and complaints are invented, and the models are scripted stand-ins.

![A regression result with the causes ranked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-regression-attribution/docs/main.webp)

## Try it

1. The **Quant research** complaint is already picked. Press **Run experiment**. The result reads **Regression** and the pass rate falls from 98% to 33%.
2. Press **Find the cause**. Changing the model back alone recovers the whole drop.
3. Under the graded tasks press **Show trace** beside util-1. The tool returned basis points and the agent reported them as a percent.
4. Pick the **Engineering** complaint, press **Run experiment**, then **Find the cause**. The busy environment is the largest cause.
5. Press the "Try fix" button for tool errors. The pass rate rises to 88% but still reads **Regression**.

## What it does

| Part | What it does |
|---|---|
| Pick a complaint | Three sample complaints, each with the release under test |
| Release under test | Seven settings you can change against the baseline, and trials per task |
| Result against baseline | Pass rate, cost, tool calls, failure types and a verdict |
| Find the cause | Puts each changed setting back on its own and ranks what returns |
| Graded tasks | Twelve tasks with a trace per task |

## Why it is built this way

- **Both runs use the same tasks and random draws.** The draws are seeded on the task and trial number. The limit: that holds because the models are stand-ins; a real model would add noise of its own.
- **The verdict is a paired test.** An exact McNemar test on the runs that flipped decides, at p below 0.05. The limit: it treats trials of one task as independent, so read it as a guide.
- **Causes are found by undoing changes.** Each changed setting goes back alone and the recovery is measured. The limit: two changes can break the same run, so the shares need not add to 100%.
- **The grader reads the answer file.** Each trial gets a fresh temporary folder, and grading uses the number written there; a trial that runs out of retries writes none and fails. The limit: this is not a security sandbox.

![The trace of one failing task](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-regression-attribution/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> E[Paired experiment]
  E --> H[Trial harness]
  H --> S[(Temporary folder)]
  H --> M[Scripted models]
  E --> V[Verdict and causes]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web framework | FastAPI, served by uvicorn |
| Page | One static HTML file |
| Database | None |
| Model | Two seeded stand-ins with set error habits |

## Run it

You need Python 3.11 or later.

```bash
pip install -e ".[dev]"
uvicorn agentattrib.api:app     # http://127.0.0.1:8000
pytest -q
```

## Technical details

- **Settings:** model, prompt, vault tool, long results, tool errors, self-check and environment.
- **Real code paths:** paging, retries and the tool's units run in code; rate limit errors and model slips are drawn from a seed.
- **API:** `/api/compare`, `/api/attribute` and `/api/trace`; FastAPI's `/docs` lists them. One to ten trials per task.
- **Privacy:** no model is called and the app stores no experiment history.
- **Tests:** they cover the three complaints, their main causes, the unit and paging faults, the statistic and the API.
- **Not included:** real model calls, sandboxing for untrusted code, and saved runs.
