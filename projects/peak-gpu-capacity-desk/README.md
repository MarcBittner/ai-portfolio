# Peak Capacity Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://peak-gpu-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Model services share one GPU pool, and at peak there is not enough of it. For whoever runs an ML platform, this
desk works out whether each service holds its p99 target, which training jobs to pause, where a smaller model has
to stand in, what share of traffic still cannot be served, and writes the plan as Ray Serve settings.

**Live demo: [peak-gpu-desk-demo.tanglement.dev](https://peak-gpu-desk-demo.tanglement.dev)**

All services, traffic, jobs, GPU counts and prices are invented.

## Try it
Press **Guided tour**, or move the peak slider, change the GPU counts, untick the two levers, or paste your own
services as CSV. On the sample at 1.3× peak, 1 of 5 services holds its target without pausing or fallback, and
5 of 5 with them.

## How it decides
- Highest priority first, each service on one GPU type, the cheapest that fits.
- Replicas: the fewest that keep p99 inside the target with utilisation at most 85%.
- If nothing fits: pause jobs that allow it, then use the fallback model, then state the share it can serve.
- p99 comes from the M/M/c queueing formula and is checked by replaying 20,000 requests through the same queue.

## Limits
Random arrivals, exponential service times and one queue per service. Batching, cold starts, network time and
splitting one service across GPU types are not modelled. The Ray Serve settings have not been run on a cluster.

## Run
    pip install -e '.[dev]'
    pytest -q
    uvicorn peakdesk.main:app --app-dir src --port 8080
