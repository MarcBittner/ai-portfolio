# SOC 2 Type II period evidence desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://soc2-period-evidence-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A SOC 2 Type II auditor asks whether each control worked for the whole period, and enterprise
customers ask the same in their security reviews. This app tests every due check in the period,
keeps an exception visible after it is fixed, writes customer answers that cannot claim more than
the evidence, and drafts the brief for leadership.

**Live demo: [soc2-period-evidence-desk-demo.tanglement.dev](https://soc2-period-evidence-desk-demo.tanglement.dev)**

All data is invented.

## Try it

1. Press **Start guided tour**, or work by hand.
2. Press **Work on SEC-1**. Choose an owner, press **Assign the fix**, then **Collect evidence now**. The exception stays.
3. Press **File management response**. The brief and the customer answer include it.
4. Under **Customer security review**, pick the question about service credentials, then one about multi-factor sign-in.
5. Give **V-31** an owner and watch the brief change. Press **Reset sample data** to start again.

## Rules

| Rule | Where |
|---|---|
| A check is on time, late, failed, missing or not yet due | `core.sample_status` |
| Collecting evidence today never removes an earlier exception | `core.Desk.view` |
| A customer answer states every exception | `core.Desk.answer` |
| Findings rank by severity, internet exposure and customer data | `core.Desk.ranked_vulns` |

## Run

```
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn periodesk.api:app
```

The data lives in memory and is shared by everyone on the page. There is no sign-in.
