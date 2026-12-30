# Post-scan step gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://post-scan-step-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team wants to add a video step to the screen a shopping app shows after a receipt scan, without
breaking the flow people rely on. This tool replays the change on made-up scans and answers ship,
hold or roll back.

**Live demo: [post-scan-step-gate.demo.tanglement.ai](https://post-scan-step-gate.demo.tanglement.ai)**

The app, its versions, the scans and how people react are invented. In particular, the chance that
someone leaves before reaching their receipt is an assumption written in `flow.py`, not a measurement.

## Try it

1. Press **Start the tour**, or press **Rushed plan** and read the decision.
2. Press **Careful plan**: the same checks pass.
3. Change one setting, press **Replay the scans**, and see which check it trips.

## What it checks

| Check | Rule | If it fails |
|---|---|---|
| Old apps keep working | no screen is sent a card the app cannot draw | roll back |
| One reward per watch | a repeated event never pays a second time | roll back |
| Points show as fast as before | p95 wait grows by at most 100 ms | hold |
| People still reach their receipt | at most 1 point fewer | hold |
| Start small | first release to at most 10% of scans | hold |

Each scan is replayed twice, with and without the change, using the same random draws, so the
difference comes from the change alone.

## Run it

```
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8151
```

`POST /api/replay` takes the change and returns the decision; `POST /api/screen` returns the cards
and the event log for one phone.
