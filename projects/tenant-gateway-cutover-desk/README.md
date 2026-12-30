# Gateway Cutover Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tenant-gateway-cutover-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Several teams are about to share one AI gateway in front of a company's own GPU pools. Before cutover, this desk
runs a bad hour (a pool loses GPUs while one team's traffic jumps), says go or no go, searches for a fix and writes
the handover files: a LiteLLM proxy config, one key per team, autoscaling rules and a runbook.

**Live demo: [tenant-gateway-cutover-desk-demo.tanglement.dev](https://tenant-gateway-cutover-desk-demo.tanglement.dev)**

All teams, pools, traffic and prices are invented. The hour is simulated and no model is called. The exported files
have not been applied to a cluster.

## Try it
Press **Guided tour**, or change a pool or team figure and run the drill. Untick the data boundary to see restricted
requests reach the outside pool.

## What the simulation does
- A minute at a time: rate limit, hourly token budget, a cache kept per team, then pools in failover order.
- Teams are served by priority. A restricted team is never routed outside while the boundary is on.
- Replicas scale on demand and take their start-up time to arrive.
- The fix search changes one pool or rate limit at a time and re-runs the hour.

## Run
```sh
pip install -e ".[dev]"
uvicorn cutover.main:app --port 8080
python -m cutover scenario.json --out handover/   # exit 0 go, 1 no go, 2 bad input
pytest
```
