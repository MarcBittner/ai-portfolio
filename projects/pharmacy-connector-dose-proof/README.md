# Pharmacy connector dose proof

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pharmacy-connector-dose-proof-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

An engineer connects a pharmacy's order system to a tablet printer. If the connector misreads one column, it prints the wrong strength. This app first sends past orders through the connector, compares each tablet with the powder that was really weighed, and says what only the pharmacist can answer.

**Live demo: [pharmacy-connector-dose-proof-demo.tanglement.dev](https://pharmacy-connector-dose-proof-demo.tanglement.dev)**

All orders, worksheets and pharmacies are invented. The printer is a stand-in.

![A connector that must not be switched on, with the most dangerous orders first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharmacy-connector-dose-proof/docs/screenshot.png)

## Try it

1. Read the red verdict. The draft connector gets 17 of 42 past orders wrong. The worst would print 7.5 mg where the pharmacy made 7.5 mcg.
2. Press **Use the rules the powder supports**. Now 41 of 42 orders match. Under **Ask the pharmacist before you leave** stand the three questions the powder cannot answer.
3. Press **Send today's orders**. Seven go to the printer. Six are held, each with its reason. Two of them wait for an answer about liothyronine.
4. Press **Send the export after the update**. Same columns, but five finished orders now read differently, so nothing is printed.
5. Press **Accept the new reading and send again**. Only new orders go out. Then press **Download connector.py**.

## What it does

| Part | What it does |
|---|---|
| Past orders, worst first | What the system says, what the connector would print, what the pharmacy made |
| How the connector reads the export | Each rule, its choices, and how many past orders each choice can explain |
| Ask the pharmacist before you leave | The open questions, with buttons for the answer |
| Today's orders | Sent, held and skipped orders, and the morning after a software update |
| Take it with you | The connector as one Python file, and a list of needs for the platform team |
| Your own files | Paste, edit or choose your own exports, worksheets and ingredients |

## How the AI is kept honest

- **The model matches columns and does nothing else.** It may say which column holds the strength. The limit: without `LLM_GATEWAY_URL` a built-in word list does this, and the page says which of the two it was.
- **It sees shapes, not orders.** It gets column names and one masked value each, such as `AAAA 9 AAAAAA`. Columns that look like patient data are left out. The limit: that is a check of the column name, so take names out of a file first.
- **The powder judges the rules.** A rule is settled when each other choice explains at least two past orders fewer, with the other rules free to bend. The limit: a mistake the pharmacy makes in each batch looks like a rule.
- **An open question holds only the orders it touches.** An order is printed when the readings still standing give the same tablet. The limit: it checks the reading of an order, not whether the prescription is right.
- **Finished orders guard the next file.** If they fit another reading better, or more than a quarter of them read differently, the run stops before printing. The limit: it needs three finished orders in the file, and it sees a change only when one of them is touched by it.

![The export after the update: same columns, new meaning, nothing printed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharmacy-connector-dose-proof/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> C[columns.py: which column is which]
  C -. optional .-> M[Model gateway]
  A --> P[prove.py: rules against weighed powder]
  P --> R[reading.py: order to tablet]
  A --> R
  R --> D[connector.py for the pharmacy]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, TypeScript, Vite |
| API and rules | Python 3.11, FastAPI, Pydantic |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/pharmacy-connector-dose-proof
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn doseproof.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server has no database and writes no file. A reload starts again with the sample.
- **The weighing:** strength, count, powder factor, extra powder, lot potency and dilution give the expected weight. Extra powder is tried from 0 to 15%. The error allowed is 3% and can be changed on the page.
- **The downloaded file:** it uses the standard library only and carries `reading.py` unchanged below its first lines. A second run prints no order again.
- **Input:** up to 1000 lines a file, one ingredient per order, tablets or capsules, mg and mcg. An order is held when its drug name points to a second ingredient, another form or another unit. A word list decides this, so an unusual name can pass.
- **Too few matches:** if the best rules leave more than a quarter of the past orders unexplained, the verdict stays red.
- **Not included:** a link to a real printer or order system, best-before dates, sign-in, an audit trail, and a check of the medical dose. It does not replace the pharmacist's check.
