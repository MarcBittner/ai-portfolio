# Prospect POC Workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://prospect-poc-workbench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQL](https://img.shields.io/badge/SQL-SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

In a sales evaluation a buyer wants to see their own problem solved, not a slide. This workbench takes
one such problem, records split across HR, payroll, device and app systems, and walks from a question to
a workflow to an API call to a written proof-of-concept sheet.

**Live demo: [prospect-poc-workbench-demo.tanglement.dev](https://prospect-poc-workbench-demo.tanglement.dev)**

All people and figures are invented.

## Try it

A guided tour on the page leads through these steps.

1. **Ask:** write a filter such as `status = "terminated" and email = "yes"` and read the SQL it becomes.
2. **Automate:** choose a trigger, a filter and actions, and see who the workflow covers.
3. **Call the API:** send an event to `POST /api/events`, with the matching curl command.
4. **POC sheet:** what has been shown so far and how each action would be delivered.

## How it works

- **Query language:** parsed in `query.py`; field names come from a fixed list and values are bound SQL parameters.
- **Data:** four SQLite tables, rebuilt in memory and read-only.
- **State:** none on the server. The workflow travels inside each request.
- **Limits:** actions are described, not performed. No sign-in and no real connectors.

## Run it

    pip install -e ".[dev]" && ruff check src tests && pytest -q
    uvicorn pocbench.api:app --port 8080
