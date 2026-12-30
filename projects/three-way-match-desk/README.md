# Three-way match desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://three-way-match-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A hardware maker should pay a supplier only when the purchase order, the goods receipt and the
invoice agree. This app joins the three in SQL, checks the data first and sends only what matched.

**Live demo: [three-way-match-desk.demo.tanglement.ai](https://three-way-match-desk.demo.tanglement.ai)**

All suppliers, orders and invoices are invented.

## Try it

A tour on the page leads through these steps.

1. With both fixes off, three blocking checks fail and nothing can be sent.
2. Switch the fixes on: repeated sync rows are dropped and typed PO numbers are read.
3. Read why each held line is held.
4. Press **Send to payments** twice: the second send adds nothing.
5. Paste your own invoice lines as CSV.

## How it works

- **Four SQL models** in `src/matchdesk/models`, written with dbt's `ref`, `source` and `var`, run in order on SQLite by a small runner. dbt itself is not used.
- **Data checks** run after the models. A failed blocking check stops the send.
- **Whole invoices:** one held line holds its invoice.
- **Sending twice:** the key comes from supplier, invoice number and amount.
- **Limits:** no real connector, warehouse or payments platform; nothing is stored; the list of sent keys lives in the open page.

## Run it

```bash
cd projects/three-way-match-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn matchdesk.app:app --app-dir src --port 8080
```
