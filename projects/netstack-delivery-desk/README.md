# Netstack delivery desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://netstack-delivery-desk.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A weekly delivery planner for a team that builds network software: what is committed, what will
miss and why, which single change would save a date, and the status note that goes to leadership.

All names, work items and numbers are invented.

## Try it

1. Press **Take the guided tour**.
2. Give NET-6 an owner. It gets a forecast date.
3. Under **Trade-offs**, press **Try it** and watch the late items.
4. Under **Use your own plan**, paste your items as CSV.

## How a date is worked out

- Items are taken in priority order, one queue for each owner. An item waits for the items it depends on.
- A person has five days a week, less the days lost to production work and interruptions.
- A trade-off is shown only after the whole plan was forecast again with that one change.

The limit: one owner to an item, no holidays, no part-time split between items, and estimates are
taken as given.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
uvicorn netdesk.api:app
```
