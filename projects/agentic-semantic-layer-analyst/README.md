# agentic-semantic-layer-analyst

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-React-3178c6)](https://react.dev/)

![agentic-semantic-layer-analyst](docs/screenshot.png)

An analytics agent that business users can ask questions in plain words, built so that a company can trust the answers. The agent never writes SQL. It picks a tool and names a metric from a governed semantic layer ("revenue", "gross margin %"), the layer compiles the query, and every answer passes standards checks. Questions outside the layer (churn, forecasts, anything destructive) are refused instead of guessed. A labelled evaluation is a release gate.

All data is made up.

## Try this (about three minutes)

1. **Ask:** press *Which region has the highest revenue?* The page shows the answer, the plan the agent chose, the SQL the layer compiled, and four standards checks.
2. Press *Compare revenue Q2 vs Q3 by region*: a second tool, with period-over-period change computed in code.
3. Press *Why did customer churn rise?* The agent refuses and runs nothing, and says which metrics it does have.
4. **Semantic layer:** the metric definitions the agent is allowed to use. Gross margin is a ratio of sums, defined once.
5. **Evaluation:** run 16 labelled questions (4 must be refused) against answers computed by a separate query. The gate blocks a release below 90%.
6. **Standards:** the rules a team follows on this system and where each is enforced. The checklist and decision log are in `docs/standards.md`.

## Why it is built this way

- **Code decides, the model plans.** A model may propose a plan (an optional checkbox when a model is reachable); the same validator that checks the rule planner checks it, and a rejected plan falls back to the rules and says so.
- **One definition per number.** Metrics live in one place, so two questions can never disagree about what "margin" means.
- **Grounded answers.** Every figure in a sentence must appear in the rows behind it.
- **Evaluation first.** Prompt, model and metric changes all pass through the same labelled cases.

## Run locally

```bash
cd projects/agentic-semantic-layer-analyst
pip install -e ".[dev]"
pytest -q && ruff check src tests
(cd web && npm install && npm run build)
PYTHONPATH=src uvicorn semanticagent.api:app --port 8080   # optional: LLM_GATEWAY_URL=<gateway>
```

## Technical details

- **Stack:** TypeScript and React (Vite) front end; Python 3.11 and FastAPI back end; in-memory SQLite seeded deterministically. One container, listens on `$PORT`, `GET /health`.
- **Semantic layer** (`semantic.py`): metrics and dimensions as data; `compile_query` validates every name and value and returns SQL with bound parameters; results capped at 50 rows.
- **Agent** (`agent.py`, `planner.py`): plan, validate, tool call (`query_metric`, `compare_periods`, `refuse`), grounded answer, checks, trace. The model planner calls an OpenAI-style gateway at `LLM_GATEWAY_URL`.
- **Evaluation** (`evals.py`): 16 cases, expected values from an independent query, refusal cases, gate 90%, also run as a test.
- **API:** `POST /api/ask`, `GET /api/catalog`, `GET /api/eval`, `GET /api/standards`.
