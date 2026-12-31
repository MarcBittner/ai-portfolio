# Old job against new job: same answer?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://member-month-parity.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PySpark](https://img.shields.io/badge/PySpark-E25A1C?logo=apachespark&logoColor=white)](https://spark.apache.org/)

A monthly job counts members, claims and dollars paid per health plan. It is moved from one machine
to many. This app runs the old and the new version on the same input, lists every month and plan
where they disagree, names the cause, and writes the sign-off note.

**Live demo: [member-month-parity.demo.tanglement.ai](https://member-month-parity.demo.tanglement.ai)**

All members, plans and claims are made up.

![The two jobs disagree, with the causes listed](docs/main.png)

## Try it

1. Press **Take the guided tour**, or start at **Run both jobs**: all 48 rows differ.
2. Tick the first three repairs. The 12 rows left are blank plan codes, which the old job dropped.
3. Tick **accept it as a meant change** and copy the sign-off note.
4. Set **Partitions** to 2 and untick the repairs: the tie between claim versions no longer shows,
   so a small trial run would miss it.
5. Under **Compare your own two outputs**, paste two CSV files.

## What is real here

The page runs both jobs in plain Python: the new one splits the rows into partitions that finish in
no fixed order. `src/mmparity/spark_job.py` is the repaired job in PySpark, and a test holds it to the
same rows and cents as the page. The demo does not connect to Databricks or AWS.

## Run it

```bash
pip install -e '.[dev]'
uvicorn mmparity.api:app --port 8080
pytest -q
```
