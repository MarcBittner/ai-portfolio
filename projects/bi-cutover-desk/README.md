# Moving old BI reports and proving the numbers match

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bi-cutover-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQL](https://img.shields.io/badge/SQL-SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A move to a new BI platform stalls when nobody can say which reports matter, or why the new
total is not the old one. This app works through both.

**Live demo: [bi-cutover-desk.demo.tanglement.ai](https://bi-cutover-desk.demo.tanglement.ai)**

The reports, owners and orders are invented.

## Try it

Press **Start guided tour**, or:

1. Read **What to move**. Change one decision and give a reason.
2. Under **Rebuild and check the numbers**, sign off R01. It is refused while figures differ.
3. Press **Apply it** on the likely cause, then sign off.
4. Ask `Net revenue by channel in August`.

## What it does

- **Assessment**: retires reports with no views or no run in 180 days, merges ones with the same fields, and estimates rebuild days.
- **One definition**: each measure's SQL is built from a few named choices (date basis, cancelled orders, returns).
- **Validation**: old and rebuilt queries run side by side; each differing figure is listed, with the single change that closes the most.
- **Sign-off**: refused while anything differs; cleared if the definition changes.
- **Questions**: fixed rules map words to a defined measure. No language model is used.

The data is SQLite in memory. It is not connected to a BI platform. Each visitor's choices are kept apart.

## Run it

```bash
pip install -e ".[dev]" && PYTHONPATH=src uvicorn bi_cutover.api:app --port 8080
pytest
```
