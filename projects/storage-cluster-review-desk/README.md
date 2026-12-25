# Storage cluster weekly review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://storage-cluster-review-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A manager of storage reliability has to tell leaders each week what will hurt customers
next, which contracts are at risk and whether security patches will be done in time. This
app works that out and drafts the report.

**Live demo: [storage-cluster-review-desk.demo.tanglement.ai](https://storage-cluster-review-desk.demo.tanglement.ai)**

The clusters, incidents, vulnerabilities and figures are invented.

![Six clusters with verdicts, and early warnings with their trends](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storage-cluster-review-desk/docs/main.webp)

## Try it

1. Open the live demo and read **Clusters this week**. Five of the six clusters are marked to act now.
2. Read **Early warning: caught before the pager**. One signal is already paging and four are on the way, each with an owner.
3. Under **Security patch schedule**, four hosts a night misses four deadlines. Set **Hosts drained per night** to 7 and press **Replan**. No deadline is missed.
4. Pick a cluster under **Runbook for** to read its patch steps.
5. Press **Draft weekly report**. With the model ticked, allow a wait. A line says who wrote the summary, and the facts are listed under it.

## What it does

| Part | What it shows |
|---|---|
| Clusters this week | A verdict for each cluster: act now, watch or healthy |
| Early warning | Signals that are paging or trending to their threshold |
| Contract SLA | Downtime used and allowed this month |
| Recurring causes and action plans | Causes behind two or more incidents, with owner and due date |
| Security patch schedule | Finish dates, deadlines met or missed, and runbooks |
| Report to leadership | A summary with its facts |
| Take it to the monitoring stack | Metrics, alert rules and a Grafana dashboard |

## How the AI is kept honest

- **The facts come from code.** Verdicts, forecasts, downtime budgets and missed patches are computed before a model is asked. The model is given facts drawn from them and words the summary alone.
- **A model draft is screened.** Simple checks look for unlisted figures, made-up cluster names, a missing act now cluster and some false lateness or limit claims, and drop a draft that fails one. Wrong statements can still pass, so a person reads it.
- **A trend warns before the pager.** A straight line through the last 14 days flags a signal that would reach its threshold within 30 days, or 45 for disk. A steep turn inside the window is smoothed over.
- **A planned patch wave keeps the serving floor.** The wave is cut to the hosts left above the number the cluster needs, after unhealthy ones. This shapes the plan and runbook; no real host is drained.

![The patch schedule with missed deadlines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storage-cluster-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Generated fleet data] --> R[Review rules]
  A --> R
  A --> W[Report writer and checks]
  W -.optional.-> G[LLM gateway]
  A --> E[Metrics, alert rules, dashboard]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 and FastAPI, served by Uvicorn |
| Page | One static HTML file |
| Model | A gateway named by `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/storage-cluster-review-desk
pip install -e ".[dev]"
pytest -q
uvicorn clusterreview.api:app --port 8080
```

## Technical details

- **Data:** six clusters and 35 days of daily figures, built in code.
- **Forecast:** a slope under 0.2% of the threshold per day is treated as noise.
- **Exports:** `/metrics` in Prometheus format, `/alert-rules.yml` using `predict_linear`, and `/grafana-dashboard.json`.
- **Runbooks:** text steps using `ipvsadm`, offered for critical vulnerabilities.
- **Without a model:** a summary built from the facts is used.
- **Not included:** sign-in, live metric collection, ticket creation and seasonal forecasting.
