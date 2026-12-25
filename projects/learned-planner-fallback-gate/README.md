# Learned planner with a fall-back gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://learned-planner-fallback-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A robot can plan its path the slow, thorough way, or ask a small neural network for a fast
guess that is sometimes wrong. This app trains a second model to score each guess, and sends
the robot back to the slow planner when the score is low.

**Live demo: [learned-planner-fallback-gate-demo.tanglement.dev](https://learned-planner-fallback-gate-demo.tanglement.dev)**

The robot cell, its obstacles and its logs are invented and simulated.

![The policy comparison table for the learned, classical and gated planners](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/learned-planner-fallback-gate/docs/main.webp)

## Try it

1. Press **Generate logs, train, calibrate**. A table shows how often the learned plan works and how far the confidence is from reality, before and after calibration.
2. Under **2. Evaluate in the loop**, compare the three policies. The learned planner alone succeeds 76.8% of the time, and the gated policy 97.8% with 22 silent failures.
3. Move **Use learned plan when confidence** down to 0.50. The robot uses the learned plan more often, and silent failures rise to 138.
4. Move it back to 0.80 and set **Data** to **new cell layout (obstacles crowd the line)**. The learned plan alone works 37.7% of the time, and the gate now falls back on almost every scene.
5. Under **3. Look at single scenes**, press a scene next to the silent failure group. The drawing shows both paths, the confidence before and after calibration, and the decision.

## What it does

One page.

| Part | What it does |
|---|---|
| Build the dataset and train | Makes the scenes, trains the planner and the scoring model, and fits the confidence |
| Evaluate in the loop | Compares learned only, classical only and gated, on familiar or new layouts |
| Success vs share of learned plans used | A chart of the trade between speed and safety across thresholds |
| Failure modes | Sorts the scenes into named cases and shows where the learned plan fails |
| Look at single scenes | Draws one scene with both paths and the gate's decision |

## Why it is built this way

- **Collisions are decided by geometry.** The models propose a path and predict its chances. A distance check between path and obstacles says whether it collides, with a safety margin, so a near miss counts as a collision.
- **Confidence is fitted on held-out scenes.** One temperature is fitted on scenes neither model trained on. It helps and does not finish the job: the calibration error on familiar layouts falls from 0.261 to 0.12.
- **The gate is judged by what gets through.** Each policy reports silent failures and collision checks per scene beside success. A silent failure is a trusted plan that collides.
- **A new layout is kept aside.** Neither model trains on it. Its obstacles are bigger and crowded along the straight line. It says nothing about other kinds of change.

![One scene showing the classical path, the learned path and the gate decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/learned-planner-fallback-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Scene simulator]
  S --> C[Classical grid search]
  S --> P
  C --> P[Learned planner]
  P --> R[Local repair search]
  S --> G[Scoring model and temperature]
  P --> G
  G --> E[Evaluation: use or fall back]
  R --> E
  R -->|training labels| G
  C --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, one static HTML page with SVG drawings |
| Models | Two small networks written in NumPy, trained in the server process |
| Data | Scenes built from a seed, held in memory, no database |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn fallbackgate.api:app --app-dir src --port 8080
```

Then open port 8080. Training starts when the server starts.

## Technical details

- **The task:** a two-leg path from one corner to the other, past four round obstacles. The classical planner checks 441 via-points and keeps the shortest that clears. The results table counts 466 checks on a fallback, because the learned attempt is counted too.
- **The learned planner:** a network copies the classical one, then 25 nearby points are checked. The shortest clear one is used, or the network's own guess when none is clear.
- **What the gate ignores:** those 25 checks already show whether a clear path was found. The gate does not use that answer when it decides. It goes by its own score, which was trained on that answer from other scenes.
- **Why classical scores 100%:** scenes the classical search cannot solve are dropped before anything is trained or scored.
- **Data:** generated from seed 7 by default.
- **Privacy:** the app takes no personal data and calls no outside service.
- **Not included:** a real robot, motion in three dimensions, or a deep learning framework.
