# Soil survey data desk with monitoring and change review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://soil-survey-data-ops.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

For a small team that records soil samples and has to keep the service behind them running. One app
holds the sample data, shows how requests are doing and checks code changes before they ship.

**Live demo: [soil-survey-data-ops.demo.tanglement.ai](https://soil-survey-data-ops.demo.tanglement.ai)**

All fields, samples and code changes are invented.

![A field map of soil samples with its summary table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soil-survey-data-ops/docs/main.webp)

## Try it

1. On **1 · Field data app**, pick a field. Read the map and the summary table.
2. Press **Set pH to 14**, then **Save sample**. The API rejects it. Type a pH of 6.5 and save again: the map and summary update.
3. Open **2 · Pipeline and observability** and press **Refresh**. The latest requests are listed with status and time.
4. Open **3 · AI change review** and press **Review change**. The first sample change is blocked.
5. Press **A clean change**, then **Review change**. It is approved.

## Screens

| Screen | What it does |
|---|---|
| 1 · Field data app | Sample map and summary for each field, and a form to add a sample |
| 2 · Pipeline and observability | Six delivery gates, request counts, mean latency and recent requests |
| 3 · AI change review | Checks a diff, gives a verdict and explains it |

## How the AI is kept honest

- **The model only explains.** It is sent up to three findings in words, not the diff. It can still explain them badly.
- **Some invented numbers throw the reply out.** A reply with digits absent from those findings, or over 600 characters, gives way to a template. Wrong words without digits pass.
- **Bad samples are stopped twice.** The API checks values, and the database has its own `CHECK` constraints. They test limits and allowed depths, not whether a reading is true.

![A review that blocks a change with two high findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soil-survey-data-ops/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A --> D[(SQLite in memory)]
  A --> O[Request counters]
  O --> P["/metrics"]
  A --> C[Pattern checks]
  C -.->|findings| M[Language model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| Server | Python, FastAPI, pydantic, uvicorn |
| Data | SQLite in memory, with `CHECK` constraints |

## Run it

Needs Python 3.11 and Node 20.

```bash
pip install -e ".[dev]"
pytest
cd web
npm ci
npm run build
cd ..
export STATIC_DIR=web/dist
uvicorn soilops.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to an OpenAI-style gateway that needs no model name or key. Without it a template explains.

## Technical details

- **Data:** three fields with generated samples from a fixed seed. Added samples are lost on restart.
- **Figures:** SQL works out the mean and range of organic carbon. Code estimates carbon stock for the top 30 cm from the averages of all samples, whatever their depth.
- **Monitoring:** `/health` and `/ready` are probes. Normal responses carry an `x-request-id` header.
- **Privacy:** recent requests are shared, so visitors see each other's activity.
- **Delivery gates:** the screen lists them from `pipeline.json`. It does not show results of a run.
- **Not included:** sign-in, a lasting database and file upload.
