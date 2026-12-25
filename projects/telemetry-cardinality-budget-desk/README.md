# Telemetry cardinality and budget desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://telemetry-cardinality-budget-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Metric bills grow one label at a time, and the cheapest cut can be the one that stops a pager
from working. This demo gives each tenant a series budget, lets a model propose pipeline rules,
and has code check a set of rules for what it would blind and measure what a passing set saves.

**Live demo: [telemetry-cardinality-budget-desk.demo.tanglement.ai](https://telemetry-cardinality-budget-desk.demo.tanglement.ai)**

The data is invented and the prices are illustrative.

![Series against budget for each tenant](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/telemetry-cardinality-budget-desk/docs/main.webp)

## Try it

1. With **Cardinality explosion** loaded, press **Ask the advisor**. Compare what it shows with the rule planner's proposal below.
2. Type a name in the **approver name** field and press **Approve** under a proposal that passes. The audit table gains an entry.
3. Press **Try a rule that blinds the pager**. It is blocked, and the burn-rate alerts show as blind.
4. Press **Draft the leader summary** to get a short text about the replayed incident.
5. Press **Customer wants per-execution charts**, then **Ask the advisor**. The rule planner says it cannot meet the goal.

## What it does

The demo is one page.

| Part | What it does |
|---|---|
| Ask the advisor | Asks a model and a rule planner for rules, and checks usable ones |
| Write a rule yourself | Checks a list of rules typed as JSON and measures a passing one |
| Approval and audit | Records approve or reject decisions in a chain of hashes |
| What reads these metrics | Lists the alerts and dashboards the check protects |
| Eval | Runs fixed cases for the check, the reply parser and the planner |

## How the AI is kept honest

- **Savings are worked out by code, not taken from the model.** The limit: each counted series stands for 100, and the prices are made up.
- **A rule that takes data away from a declared alert or dashboard is blocked.** The limit: the list of readers is written by hand, so a reader left off it is not protected.
- **A rule that drops the namespace label is blocked.** Tenant budgets and customer views depend on it. The limit: this guards that label alone.
- **Approval needs a name and the hash of the rules on screen.** The limit: the name is not verified, and nothing is applied to a real collector.
- **Digit groups in a leader summary are compared with the incident facts, and a new one brings in a template.** The limit: number words are not read, and a form such as .8 is read as 8.

![A rule blocked by the check, with the alerts it would blind](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/telemetry-cardinality-budget-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One page] --> A[FastAPI]
  A --> N[Rule planner]
  A -->|advise or summarise| G[Model gateway]
  G --> S[Parse and ground the reply]
  N --> C[Check against readers]
  S --> C
  C --> M[Count series and price]
  A --> L[(Audit list in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and Pydantic |
| Front end | One page of plain HTML with its own script |
| AI | A model behind a gateway, for proposals and the summary |
| Data | Series written out by code for four tenants and six metrics |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. Run from the project folder, inside a virtual environment.

```bash
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
python -m cardbudget.evaluate
uvicorn cardbudget.api:app --port 8080
```

Then open port 8080 on your own machine. Set `LLM_GATEWAY_URL` to turn the model on. Without it the planner and the checks still run.

## Technical details

- **Rules:** drop a label, drop a metric, keep some histogram buckets, or set the days of hot storage. The page renders collector and Prometheus config from the drop and bucket rules.
- **Alerts:** a replay of one 45 minute incident against a 99.9% success target, with two paging rules and one ticket rule.
- **Planner:** a greedy search over rules that pass the check, without a model. It is not optimal.
- **Privacy:** there is no sign-in. The audit list, with the names typed, is shared by visitors, and a restart clears it.
- **Eval:** it scores the code around the model, not the model.
- **Not included:** a real collector. The generated config has not been run against one.
