# Factory environment reliability proof

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://factory-env-reliability-proof.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A factory runs its floor on its own cloud environment, and the contract promises uptime,
speed, recovery and fresh data. This app grades each promise month by month and writes the
report the customer would read.

**Live demo: [factory-env-reliability-proof.demo.tanglement.ai](https://factory-env-reliability-proof.demo.tanglement.ai)**

All data is made up. No cloud account, database or pipeline is touched.

![A month's scorecard with each promise and its result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/factory-env-reliability-proof/docs/main.webp)

## Try it

1. "A quiet month" is open and every promise is met. Under the results, two events did not count as downtime: an announced upgrade and a failure one probe saw.
2. Pick "An availability zone failed". It is still met. Type 20 in the outage box and press **Grade again**: availability is missed.
3. Pick "Search got slow and the pipeline fell behind". Uptime is perfect and two promises are missed.
4. Pick "Perfect uptime, recovery never proven". The restore test is 74 days old and the data was not checked, so two results are "not proven".
5. Press **Write the monthly report**, then **Run the eval**.

## What it does

| Part | What it does |
|---|---|
| Pick a month | Four made-up months |
| Change the conditions | Adds an outage or changes the age of the last restore test |
| Outside probes: what counted as downtime | Each event, whether it counted and why |
| Latency, milliseconds | P50, P95 and P99 for four operations |
| The customer report | A model draft that passes the check, or a report written by code |
| Does the check hold? | Expected results per month and bad drafts that must be refused |

## How the AI is kept honest

- **Code decides each result.** The grades come from `measure.py`, and the model is given them as facts. Limit: the measurements are sample data typed into `world.py`.
- **Downtime needs two of three probe regions.** An announced maintenance window is left out too. Limit: a failure that one region sees, however long, does not count.
- **An old or unchecked restore test is not proof.** Recovery time and data loss then show as not proven. Limit: a value over its limit shows as missed instead.
- **A model draft must pass a check.** The draft is cut to 900 characters. It is held back if it matches the "all met" wording patterns while something is open. Limit: "Part search and data pipeline freshness had no problems" gets through.

![A report under the scorecard](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/factory-env-reliability-proof/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Grading in code]
  G --> W[(Sample months)]
  A --> R[Report and check]
  R -->|facts| M[Model endpoint, optional]
  A --> E[Eval]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its own script |
| Model | A chat completions server, optional |
| Tests | pytest and `evaluate.py` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/factory-env-reliability-proof
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m proof.evaluate
uvicorn proof.api:app --port 8080    # http://127.0.0.1:8080
```

To use a model, set `LLM_GATEWAY_URL` before you start. The request sends no key and no model name. Without it, code writes the report and the page says so.

## Technical details

- **Availability:** a 30-day month and a 99.9% target, which allows 43.2 minutes of downtime. The percentage is cut to three decimals, not rounded up.
- **Other limits:** restore within 60 minutes, at most 15 minutes of data lost, a restore test no older than 31 days, pipeline lag within 30 minutes.
- **Latency:** percentiles are given per month in the sample data, not computed from requests.
- **Model failures:** if the server refuses the connection, code writes the report. A mistyped address or a reply in an unexpected shape can fail the request.
- **Privacy:** the model request carries the month's made-up facts and a visitor id.
- **Data:** no database. Changed conditions are not saved.
- **Not included:** real probes, real cloud metrics, accounts or delivery of the report.
