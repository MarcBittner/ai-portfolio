# Data solution shaping desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-solution-shaping-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A client asks to reach its known customers in paid media. Before anyone quotes it, somebody has to know whether
the records can be matched, what it costs to run, and whether it should be built once or for everyone.

**Live demo: [data-solution-shaping-desk.demo.tanglement.ai](https://data-solution-shaping-desk.demo.tanglement.ai)**

All records, clients and rates are made up.

## Try it

1. Press **Take the tour**, or change the client's ask.
2. **Proof test** runs the match rules as SQL and shows coverage, precision and the wrong links.
3. **Shape the solution** gives the recommendation: custom, repeatable or product, effort against the date, a monthly
   Snowflake estimate, the architecture, risks, a plain-language summary and the next questions.

## How it works

Fixed rules in Python (`src/shapingdesk`). No model is called. The match SQL runs on SQLite over 500 generated
records with a hidden true identity; it uses functions Snowflake also has but has not been run on Snowflake. The
cost and effort rates are rules of thumb written in `plan.py`, not measured.

## Run it

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn shapingdesk.api:app --port 8080
```
