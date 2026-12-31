# Source change gate for a Medallion warehouse

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://medallion-change-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

An application team changes a PostgreSQL table, and a lender's finance or risk report is wrong
the next morning. This app rebuilds the bronze, silver and gold layers with the change before it
ships, runs the tests, and holds the publish when one fails.

**Live demo: [medallion-change-gate.demo.tanglement.ai](https://medallion-change-gate.demo.tanglement.ai)**

All data is invented. Each run starts from the same rows.

## Try it

The page opens with a four-step tour. Without it:

1. Pick **Store loan amounts in cents**, press **Try the change**. The range test fails, the publish is held, and the numbers Finance would have seen are shown in red.
2. Press **Apply the repair and rebuild**. It passes.
3. Pick **Add a hardship-plan loan status**. Without the status test the late rate would have fallen.
4. Pick **Rename principal to principal_amount**. The silver build fails.
5. Pick **Add a sales channel column**. It passes.

## How it works

- `source.py` makes the rows and applies each change to them.
- `models.py` holds the silver and gold SQL, four tests, the column lineage and the repairs.
- `gate.py` builds everything in an in-memory SQLite database and publishes only when no test fails.

It runs on SQLite. It does not connect to PostgreSQL, Snowflake, dbt or Fivetran; the tests are
written the way dbt tests are, as queries that return the rows that break them.

## Run it

```bash
pip install -e ".[dev]"
pytest -q
uvicorn changegate.app:app --port 8080
```
