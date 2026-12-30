# Shared GPU Training Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-gpu-training-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A research team shares a few GPUs, and a slow or broken training run costs everyone a day. This app
says why a run is slow, what a stopped machine costs with and without checkpoints, and whether a
better score is more than seed noise.

**Live demo: [shared-gpu-training-desk.demo.tanglement.ai](https://shared-gpu-training-desk.demo.tanglement.ai)**

All runs, timings and scores are made up. Nothing is trained: fixed rules and arithmetic only.

## Try it

1. Run A is waiting for data. Set loader processes to 8.
2. Pick Run C and swap the slowest machine.
3. Drag the step where the machine stops and change how often a checkpoint is saved.
4. Compare a change over 3 seeds, then 5.
5. Copy the note for the team.

## The rules

| Question | Rule |
|---|---|
| Waiting for data | the middle GPU waits for images more than 20% of a step |
| Small batches | more than half of a step is cost paid once a step |
| One slow worker | one GPU computes more than 1.25 times as long as the middle one |
| Restart | steps since the last save are done again; with no save, all of them |
| How often to save | about the square root of 2 x save time x time between stops (Young) |
| Real or noise | exact permutation test on the two groups of scores, bar at 5 in 100 |

## Run it

```bash
pip install -e ".[dev]"
pytest -q
uvicorn traindesk.main:app --port 8080
```
