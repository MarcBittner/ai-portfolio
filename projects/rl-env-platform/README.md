# RL environment run registry

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rl-env-platform.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A team training software agents can see one overall score hold up while the agent gets much worse at one
kind of task. This app records each training run, compares runs task by task.

**Live demo: [rl-env-platform.demo.tanglement.ai](https://rl-env-platform.demo.tanglement.ai)**

The environments and support tickets are invented. Training runs on small grid and ticket tasks.

![Guided steps and the run registry with four trained runs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rl-env-platform/docs/main.webp)

## Try it

1. Press **1. Compare tuned vs the new candidate**. Success on the `lava` slice fell from 1 to 0, and the other slices did not change.
2. Press **2. Explain the difference (AI)**. A short explanation appears, with a label saying whether a model or the code wrote it.
3. Press **3. Run the regression gate**. It is blocked and names `lava`.
4. Press **4. Replay a failed episode**, then **5. Queue a job with a worker fault**. The candidate walks into lava it was paid to enter. The job succeeds on its second attempt.
5. Press **6. Reproduce the candidate run**. The run is trained again and the result hash matches the stored one.

## What it does

The app is one page.

| Part | What it does |
|---|---|
| Try this | The six guided buttons |
| Run registry | Each run with its trainer label, environment hash, evaluation set, seed and scores |
| Queue a job | Domain, preset, seed and episode count, with an optional injected fault or forced re-run |
| Environment domains | A grid world and support ticket routing, each split into four slices |
| Compare two runs | Per slice differences, with the written explanation |
| Regression gate | Passes or blocks a candidate against a reference |
| Failed episodes | Replays a failed attempt from a run |

## How the AI is kept honest

- **The model narrates, code gates.** The gate compares success on each slice and the mean return overall, with a limit of 0.05 on either drop. The model has no part in it.
- **Figures get a rough check.** Digits in a reply are matched against the comparison, and a mismatch the check finds swaps in the code's summary. Plenty gets past it, such as numbers in words or with commas, and a right number in the wrong sentence.
- **A run records what made it.** It stores the config, seed, evaluation set, a hash of the environment source and a hash of the result. The trainer revision is a label, not a hash of the trainer.
- **Same inputs, no second training.** A job with the same domain, config, seed, environment hash and evaluation set points at the existing run, unless forced.

![A blocked gate with the slice that got worse](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rl-env-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> J[jobs.py: queue and retries]
  J --> T[trainer.py: tabular Q-learning]
  T --> E[envs.py: domains]
  J --> R[registry.py: SQLite]
  A --> G[analysis.py: compare and gate]
  A --> S[summarise.py: checked summary]
  S -->|optional| M[model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Store | SQLite, in memory by default |
| Page | One HTML file with its own script |
| Model | Optional, through a gateway |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer. Run from this folder. The app is then on port 8080.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/rlenv gate --reference tuned --candidate regressed   # exits 1
.venv/bin/uvicorn rl_env_platform.api:app --port 8080
```

Set `LLM_GATEWAY_URL` for model-written explanations. Without it the page shows the code's summary.

## Technical details

- **Training:** tabular Q-learning. In the web app, queued jobs run in one worker thread. Each result is scored on 30 fixed seeds per slice.
- **Retries:** at most three attempts, only for transient faults. The injected one is the only transient fault built in.
- **Metrics:** `GET /metrics` reports queue depth, job states, retries, repeats skipped, training seconds of queued jobs and summary counts.
- **Adding a domain:** a class in `envs.py`, an entry in `DOMAINS` and presets in `trainer.py`.
- **Restarts:** by default the registry is held in memory, so it returns to the four preloaded runs.
- **Privacy:** there is no sign-in. A summary request sends the run comparison and an address for rate limiting.
- **Not included:** separate workers and large models.
