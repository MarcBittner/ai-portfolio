# Model training run orchestrator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://post-training-run-orchestrator-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that fine-tune AI models lose hours to slow workers and crashed machines. This app
simulates those training runs on a 16-GPU cluster, so you can break one and see what the
break costs.

**Live demo: [post-training-run-orchestrator-demo.tanglement.dev](https://post-training-run-orchestrator-demo.tanglement.dev)**

Stage times, faults and training curves are invented. No GPU is used.

![A synchronous and an overlapped run compared, with the bottleneck named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/post-training-run-orchestrator/docs/main.webp)

## Try it

1. Leave **Mode** on RL and press **Run synchronous**. You see 32.5 minutes, 35% useful GPU time, and slow rollout workers named as the bottleneck.
2. Press **Run overlapped**. Turnaround drops by 36% and useful GPU time rises to 55%. The reward curve ends lower, because the learner now works on older rollouts.
3. Press **Crash, no checkpoints**, then **Crash, checkpoint every 10**. A worker dies at step 42 of 60. The first run recomputes 42 steps, the second 2.
4. Press **Sweep checkpoint interval**. A table compares four checkpoint intervals and no checkpoints, over crashes at seven points of a run.
5. Press **Show runs and model lineage**, then **Replay the last run**. You see the stored runs and their checkpoints, and the replay reports identical.

## What it does

The app is one page with these parts.

- **Launch a run:** pick reinforcement learning, distillation or fine-tuning, then run it with stages in order or overlapped. You get turnaround, useful GPU time, a time per stage, a curve and an event log.
- **Break a worker:** a crash with or without checkpoints, a loss that turns into NaN, and the interval sweep. These runs use fine-tuning, except the sweep, which uses RL.
- **Tracking:** each stored run with its mode, overlap, checkpoint interval, fault and curve hash, the dataset versions, up to 12 model checkpoints with their parents, and replay.

## Why it is built this way

- **The GPU figure counts useful time, not busy time.** Work redone after a fault, idle waiting and communication are left out, so a fault shows up as lost output. The figure comes from simulated stage times, not from a real cluster.
- **A run depends only on its settings and seed.** Running the same settings gives the same turnaround and curve, and replay compares those two. This holds for one version of the simulator.
- **The curve check after a crash is weak evidence.** Each point on a curve is a formula of the step number, so a recovered run matches a clean one by construction.
- **The bottleneck line comes from fixed rules.** It looks at lost work, then, in runs without overlap, slow rollout workers, then the longest stage. It names one cause, even when two matter.

![A crashed run recovered from a checkpoint, with steps recomputed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/post-training-run-orchestrator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI]
  A --> S[Simulator]
  A --> M[(Runs held in memory)]
  S --> T[Times, curve, events, checkpoints] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Simulator | Python standard library |
| Page | One HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/post-training-run-orchestrator
pip install -e ".[dev]"
pytest -q
uvicorn ptrun.api:app --port 8042
```

Then open http://127.0.0.1:8042.

## Technical details

- **Stage times:** in RL and distillation, each of 8 rollout workers draws a random time from a seeded generator, and the step waits for the slowest. The learner and the teacher use 8 GPUs, and fine-tuning uses all 16.
- **Overlap:** after the first step, a new rollout batch is generated while the rest of the step works on the last one. In fine-tuning it hides data loading.
- **Fault costs:** a lost worker costs half a step, then 30 seconds to notice, 45 to replace and 15 to load a checkpoint, charged even when there is none. A NaN loss costs the step and a 15 second load. Both then redo the steps since the last checkpoint. Writing a checkpoint takes 12 seconds.
- **Quarantine:** the event log says the bad batch is quarantined, but the replay runs that step again with the same batch.
- **Storage:** runs live in the server's memory, up to 40 per browser and 300 browsers, and are lost on restart.
- **Tests:** pytest covers the simulator and some API calls.
- **Not included:** real training, real GPUs and sign-in.
