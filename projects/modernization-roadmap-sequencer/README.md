# Modernization Roadmap Sequencer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://modernization-roadmap.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A federal services contractor has twelve technology projects (Microsoft 365 GCC High, SharePoint,
Entra ID, HubSpot, Power Platform, Azure and more), one budget, a small team and a CMMC assessment
coming. This tool places the projects into a three-year plan and says whether the date holds.

**Live demo: [modernization-roadmap.demo.tanglement.ai](https://modernization-roadmap.demo.tanglement.ai)**

All data is invented. It is a planning aid, not a compliance determination.

## Try it

1. Press **Take the guided tour**.
2. Lower **Budget per year** and watch which projects slip and why.
3. Untick the GCC High move: everything that depends on it is deferred and the date no longer holds.
4. Press **Copy the brief** for the one-page summary.

## How it places work

Projects the assessment needs, and what they depend on, go first; the rest follow by value per
dollar. Each starts in the first quarter where its dependencies are finished, people are free and
the year's money is left. The order is greedy, so it can miss the best possible mix.

## Run it

```sh
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn sequencer.api:app --port 8080
```
