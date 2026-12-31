# Accelerator Tradeoff Bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://accelerator-tradeoff-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Choosing the next accelerator means knowing what limits a model today: compute, memory bandwidth,
memory capacity or the links between chips. This page estimates that for two designs and shows
where more silicon would help.

**Live demo: [accelerator-tradeoff-bench.demo.tanglement.ai](https://accelerator-tradeoff-bench.demo.tanglement.ai)**

All chips, models, prices and areas are made up.

![What limits each of the two designs](docs/screenshot.png)

## Try it

Press **Guided tour**. Or by hand: set the context to 200000 and watch the limit move, then pick
the 16T model and see how many chips it needs.

## What it does

| Part | What it does |
|---|---|
| Analytical model | Time of a decode step from compute, memory traffic and collectives; first-token time; energy and cost per token |
| Silicon budget | 25% more of each resource, ranked by throughput gain per invented area |
| Techniques | Speculative decoding, sliding-window and linear attention, 4-bit weights, larger batch |
| Traffic | Discrete-event queue of 200 seeded requests, continuous against static batching |
| Note | A short decision record written from the results |

## Limits

- Not calibrated against any hardware. Peak rates are used as sustained rates.
- Tensor parallel only; no pipeline or expert parallel placement, no expert imbalance, no network congestion.
- The draft model's own cost is left out.

## Run

```sh
pip install -e ".[dev]" && pytest -q
uvicorn bench.main:app --port 8080
```
