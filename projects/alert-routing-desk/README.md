# Alert routing desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://alert-routing-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A burst of alerts becomes one incident with a proposed owning team and the evidence for it.
Thin evidence goes to a person, and no fix runs without a named approval.

**Live demo: [alert-routing-desk.demo.tanglement.ai](https://alert-routing-desk.demo.tanglement.ai)**

All services, teams, runbooks and incidents are made up.

## Try it

1. Press **Checkout broken, storage underneath**: five alerts, one incident, routed to the storage owner rather than the storefront.
2. Type your name and press **Approve and run**.
3. Press **Not enough to go on**: it asks a person.
4. Press **Score at this bar**, raise the bar, score again.

## How it decides

- Alerts group when one service depends on the other, over a small service graph.
- Each suspect gets points from its own alerts, the services that depend on it, matching runbooks and past incidents (BM25), and recent changes. It loses points when something it depends on is alerting.
- Confidence is the lead over the next team. Below the bar, a person picks.
- A fix runs only when a named person approves the exact incident they were shown. The run is simulated.

## Limits

- No language model is called; the channel message is filled from the scored evidence.
- The 200 scored outages come from the same made-up estate, so the figures say how the rules behave on it, not on real alerts.

## Run it

```
pip install -e '.[dev]'
pytest
uvicorn router.api:app --port 8080
```
