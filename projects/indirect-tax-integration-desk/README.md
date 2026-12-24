# Indirect Tax Integration Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://indirect-tax-integration-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A tax systems team has to get the right sales tax, VAT or GST onto each invoice and purchase
before it reaches the accounting ledger. This desk checks each document, stops the wrong ones,
says why, and lets the team fix them without posting one twice.

**Live demo: [indirect-tax-integration-desk.demo.tanglement.ai](https://indirect-tax-integration-desk.demo.tanglement.ai)**

All customers and documents are invented, and the tax rates are simplified.

![Documents with their billed tax, engine tax and exceptions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/indirect-tax-integration-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The tiles show 3 blocked exceptions, 5 ready to post and 0 posted.
2. Press **Post all ready**. Four post, and the accounting system times out on INV-1005. Press **INV-1005**, then **Retry posting**, then **Send again**. The last answer says it is already in the ledger.
3. Press **INV-1002** to read how the tax was decided: the exemption certificate has expired. Press **Add certificate**, then **Post to ERP**.
4. Under **Tax rule change**, press **Run regression**. One document would change. Type the same name as in **Your name** into **Approver name** and press **Approve and publish**: it is refused. Use another name, and it is published.
5. Press **INV-1006**, then **Re-issue in billing** and **Post to ERP**.

## What it does

| Part | What it does |
|---|---|
| Documents from source systems | Billed tax beside calculated tax, with the status and the exception |
| How the tax was decided | The steps for one document, and the button for its fix |
| Tax rule change | A proposed rate, what it would change, and the approval |
| Audit log | Who did what, newest first |

## Why it is built this way

- **An open tax exception stops the posting.** The server refuses a missing rule, a missing or expired certificate, and a tax difference. The limits: a document that timed out is marked blocked too, but **Retry posting** posts it. A new certificate needs a number and an expiry on or after the document date, so an invented number clears the exception.
- **A retry does not post twice.** The ledger holds one entry per document, and a second request gets that entry back. The limit: the ledger is in memory. The sample timeout records no entry, so a reply lost after a successful posting is not acted out.
- **A rule change is tried first.** It is run against the documents on file, and the result marks posted ones that need an adjustment. The limit: the app shows the adjustment but does not make it. The old amount stays in the ledger.
- **The author does not approve their own change.** Names are compared without case or outer spaces, and the refusal is logged. The limit: names are typed and there is no sign-in, so a second name is not proof of a second person.

![A tax rule change with its regression result and the approval form](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/indirect-tax-integration-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> F[FastAPI routes]
  F --> S[Store: posting, rule changes, audit]
  S --> E[Tax engine]
  S --> M[(Documents, rules, ledger and log in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Data | Python objects in memory, no database |
| Page | One HTML file with its script inside |
| Tests | pytest, with ruff for style |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/indirect-tax-integration-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m taxdesk   # http://localhost:8080
```

## Technical details

- **Calculation:** `engine.py` picks the latest rule in force on the document date, then checks exemption and reverse charge. Money is `Decimal`, rounded half up to the cent.
- **Audit log:** each entry carries a short hash made from its content and the entry before. The app does not check the chain itself.
- **State:** visitors share it. It returns to the sample on restart or reset.
- **API:** the routes are listed at `/docs`. A rate has to be between 0 and 50.
- **Tests:** they cover the exceptions, the certificate fix, the retry, the approval rule and refused rates.
- **Limits:** no commercial tax engine, no live billing or accounting connection, no tax returns and no sign-in. The rates are not tax advice.
