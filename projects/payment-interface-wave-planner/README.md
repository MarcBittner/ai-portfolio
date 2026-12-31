# Interface deadline planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payment-interface-wave-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A bank must move its payment messages from SWIFT MT to ISO 20022 by a regulator's date, across 200 interfaces.
This app plans the waves with two separate limits, engineers and security review seats, and shows which one sets the date.

**Live demo: [payment-interface-wave-planner.demo.tanglement.ai](https://payment-interface-wave-planner.demo.tanglement.ai)**

The bank and its interfaces are invented. No bank system and no integration platform is connected.

## Try it

Press **Start** in the box at the top: a tour of five steps. Or plan your own list under **Your data**.

## What it does

| Part | What it does |
|---|---|
| Plan | Schedules interfaces in dependency order, at most two engineers each, then a security review seat |
| Levers | Runs the same plan with one thing changed and shows how many more make the date |
| Interfaces | Target pattern, reason, and the review board's likely question for each one |
| Standards | Five written rules and the interfaces that break them |
| Bid text | The architecture and estimate section of a proposal, from the current plan |

The rules are plain code, with no language model. The figures (3.5 build days a week, translation at 40 % of the native effort) are assumptions of the sample, not measurements.

## Run

```
pip install -e '.[dev]'
pytest -q
uvicorn ifplan.main:app --app-dir src --port 8080
```
