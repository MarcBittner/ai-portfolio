# Training Layout and Hang Triage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://training-layout-triage.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Two questions from large training runs: how should this model be cut across the GPUs, and which rank
stopped the run?

**Live demo: [training-layout-triage.demo.tanglement.ai](https://training-layout-triage.demo.tanglement.ai)**

All jobs and logs are made up. Nothing is trained and no GPU is used: the memory figures are rough
arithmetic, and the triage is fixed rules over log lines.

## Try it

1. Press **Guided tour**.
2. Or change the job and press **Plan**: TP, PP, EP and FSDP layouts, memory per GPU, which fit.
3. Under **A run hangs**, pick a sample or paste lines and press **Find the rank**.

## Limits

The memory rules are printed on the page. Speed is not estimated. The triage reads its own simple line
format, not raw NCCL logs, and assumes call numbers count the same on every rank. A real plan should be checked against a short run on the hardware.

## Run

```
pip install -e ".[dev]" && pytest
uvicorn layouttriage.main:app --app-dir src --port 8080
```
