# Payer rule QA desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payer-rule-qa-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When software reads a patient chart to ask a health plan for approval, someone has to check
what it read, against the chart and against that plan's rules. This app is that check.

**Live demo: [payer-rule-qa-desk-demo.tanglement.dev](https://payer-rule-qa-desk-demo.tanglement.dev)**

All plans, policies, patients and AI answers are made up. No model is called.

![A caught error with the chart line that proves it](docs/screenshot.png)

## Try it

1. Press **Start the guided tour**, or work down the page.
2. On **Patient A**, mark **Weeks of therapy attended** as **Wrong** and press **Check my audit**. The chart line shows 4 weeks, not 8, and the request would have gone out as ready.
3. Read the decision tree and open the process guide.
4. Under **A plan changes a rule**, raise the weeks for Northfield Health Plan to 10 and press **Preview the change**, first without and then with a written source.

## Run it

```bash
cd projects/payer-rule-qa-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn ruledesk.api:app --port 8080
```

## Technical details

- **Truth:** each chart field is held with the line that shows it; the AI answers are fixed text with planted errors.
- **Decision tree:** one function walks the plan's rule for both the chart facts and the AI answers.
- **Metrics:** one SQL query over SQLite in memory, shown on the page.
- **State:** none. Nothing typed is kept. No login.
