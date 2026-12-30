# Use-case value desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://usecase-value-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a company builds a prediction model, someone has to choose the decision, say what it is
worth to finance and check afterwards that it delivered. This app does those four steps.

**Live demo: [usecase-value-desk-demo.tanglement.dev](https://usecase-value-desk-demo.tanglement.dev)**

All data is made up. The model scores are simulated; no model is trained.

## Try it

1. Press **Start the guided tour**, or work down the page.
2. Pick a decision. They are ranked by money at stake times data readiness.
3. Move the slider and read the backtest against today's rule. Tick the after-the-fact column: the value jumps and the brief can no longer be signed.
4. Press **Check and sign the brief** on the first decision. It signs and writes a one-pager.
5. Set the share of flags the staff act on and press **Measure delivered value**.

## What a signature needs

All six fields filled, a time window in the prediction target, one role as owner, a number in
the success KPI, recorded past outcomes, no after-the-fact column, and a model worth more than
today's rule. These are pattern checks, not a judgement of the content.

## Run it

```bash
cd projects/usecase-value-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn usecase_desk.api:app --port 8080
```

## Technical details

- **Ranking:** one SQL query over SQLite in memory, shown on the page.
- **Backtest:** 4,000 seeded cases per decision; bad cases get a higher score on average, by a fixed amount for the rule, the model and the leaked column.
- **Value:** (bad cases found x share saved x cost) minus (cases acted on x cost of acting), scaled to a year.
- **State:** none. Nothing typed is kept. No login.
