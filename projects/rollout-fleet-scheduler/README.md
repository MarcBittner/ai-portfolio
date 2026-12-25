# Rollout fleet scheduler

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rollout-fleet-scheduler.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that train models run many short agent tasks, called rollouts, on rented GPUs that can
be taken back at any moment. This app simulates six ways to run that work and shows what each
one costs in time, money and lost work.

**Live demo: [rollout-fleet-scheduler.demo.tanglement.ai](https://rollout-fleet-scheduler.demo.tanglement.ai)**

The data is invented: every figure comes from a small model of the machines, not from real GPUs.

![Six scheduling policies compared, with time, cost and lost work](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rollout-fleet-scheduler/docs/main.webp)

## Try it

1. Keep the **Workload** menu on **RL rollouts, long tail** and the **Preemptions** menu on storm. Read the table of six policies.
2. Press the row **auto-spot**, then the row **auto-spot-ckpt**. Both may use 2 to 16 spot machines, and reach 16 at once. The first restarts lost work and ends with 3 failed rollouts. The second resumes from a checkpoint and ends with none, with far fewer GPU seconds lost.
3. Choose a **Goal**, then press **Ask the advisor**. A model answers with a letter, and the page says whether the code accepts it and which option the code itself would pick.
4. Press **AI note on selected run** for a short summary of the chosen row, with a line saying where the text came from.

## What it does

| Part | What it does |
|---|---|
| Policy table | Done, failed, time, cost, preemptions, lost GPU seconds, utilisation and peak machines for six policies |
| Selected run | Headline figures and a line chart of machines billed, machines busy and queued rollouts |
| Advisor | Sends the six results and your goal to a model, then checks the answer |
| AI note | A short note about one run from a model, or a fixed template |
| Eval | Known-answer checks on the simulator and on the judging of picks |

## How the AI is kept honest

- **The code judges the pick.** The model's letter is compared with the goal's limits and with the best option the code can compute. A pick that breaks a limit is replaced by the code's choice. A weaker pick that still meets the goal is shown, and marked as not the best.
- **A note with an unknown number is dropped.** If the reply contains a run of digits that is not in the run's facts, or is longer than 600 characters, the template is shown. This check does not test what a number refers to, or numbers written as words.
- **The page runs without a model.** With no gateway set, the advisor shows the code's choice and the note is the template. The same happens when the gateway refuses the connection or answers with an HTTP error. A reply in an unexpected shape can still end in an error message.
- **The same inputs give the same results.** Rollout lengths and preemption times come from a fixed seed. Changing the seed in code changes the figures.

![The advisor's pick checked against the code's own choice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rollout-fleet-scheduler/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[One second tick simulator]
  A --> J[Goal judge]
  A --> C[Number check]
  A -->|optional| G[Model gateway over HTTP]
  G --> J
  G --> C
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with a short script |
| Data | Computed in memory, no database |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m rolloutsched.evaluate
uvicorn rolloutsched.api:app --port 8000
```

Then open http://localhost:8000. Set `LLM_GATEWAY_URL` to add model answers.

## Technical details

- **Machines:** a new one needs 90 seconds to start and is billed for at least 60. Toy prices per GPU hour: spot $0.90, on-demand $2.80.
- **Preemption:** calm means 1 per GPU hour and storm means 6. On-demand machines are not preempted.
- **Retries:** a rollout that is interrupted on its fourth start counts as failed. A hedge machine taking over is not counted as a start. A checkpoint every 60 seconds costs 3 seconds to write.
- **Hedging limit:** the hedged policy assigns a second machine to a slow rollout, but that machine does no work unless the first is preempted. Its shorter times come from allowing 24 machines instead of 16, so do not read them as a gain from hedging.
- **Advisor reading:** the first capital letter A to F that stands alone in the reply is taken as the pick.
- **Workloads:** 240 rollouts with a long tail, or 160 of similar length.
- **Not included:** real GPUs, real training, sign-in, and saved history.
