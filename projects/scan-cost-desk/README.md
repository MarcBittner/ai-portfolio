# Scan cost desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://scan-cost-desk-demo.tanglement.dev)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A tool for a data team that serves analysts of a mobile app: what a query reads and costs on
date-partitioned tables, whether a cheaper rewrite gives the same answer, and whether today's load
is fit to publish.

All data is made up.

## Try it

1. Press **Take the guided tour**.
2. Pick a question and press **Run both**.
3. Remove the `dt` filter from the rewrite and run again.
4. Under **Today's load**, load a file that was delivered twice.

## How the cost is worked out

- The daily tables are written as Parquet, one folder for each day. Bytes are the compressed sizes of
  the columns a query names, in the days its `dt` filter keeps.
- Price: $5 per TB read, at least 10 MB a query. Each made-up row stands for 20,000 rows.
- The ready-made queries run in DuckDB, not in Athena. There is no Glue catalog and no Iceberg table here.

## A visitor's SQL

It is parsed and costed, never run. The answers shown belong to the ready-made queries, which the app
runs once when it starts.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
uvicorn scandesk.api:app
```
