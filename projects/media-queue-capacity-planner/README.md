# Render queue capacity planner

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Image and video jobs wait in a queue and Kubernetes pods work through them. This tool runs one
day of that: how long jobs wait, what the pods cost, what would page someone, and the KEDA and
Terraform that match the settings.

Traffic and prices are made up.

## Try it

Press **Take the tour**, or **Run the day** and then **Find the cheapest fix**.

## Run it

```bash
cd projects/media-queue-capacity-planner
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn mediaq.api:app --port 8080
```

## Limits

- A model of one queue and one pool in 10 second steps, not a load test.
- It assumes one pod per node, and spot pods are taken back once, at 19:00.
- The search tries a fixed grid and can miss a cheaper setting.
- The generated config is a starting point and has not been applied to a cluster.
