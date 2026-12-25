# Certified Data Cutover

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://certified-data-cutover-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A company that rents wearable heart monitors is moving its reports to a new data platform.
The risk is that the new numbers quietly disagree with the old ones, or that a report
exposes patient data. This demo compares old and new row by row and blocks the unsafe step.

**Live demo: [certified-data-cutover-demo.tanglement.dev](https://certified-data-cutover-demo.tanglement.dev)**

All clinics, patients, orders and amounts are invented.

![Parity check showing clinic rows that differ between the old and new platform](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/certified-data-cutover/docs/main.webp)

## Try it

1. Press **Reset sample data**. On **Move to Fabric**, under "Monitor rentals by clinic", press **Run parity check**. It fails: two clinics are split across duplicate accounts.
2. Open **Master data**. Press **Merge** on the two pairs marked "same tax ID". On the pair marked "DIFFERENT tax ID", press **Merge** to see the refusal, then **Keep separate**.
3. Back on **Move to Fabric**, press **Run parity check**, **Certify model** and **Retire old report** for the same report. All three now succeed.
4. Under "Patient wear hours by month", press **Run parity check** (November differs), **Remove repeated load**, **Run parity check** again, then **Certify model**.
5. Open **Publish gate**. Press **Publish report** to see it blocked, then **Apply required fixes** and **Publish report**. **Audit evidence** logs what went through, and the blocked publish.

## Screens

| Screen | What it does |
|---|---|
| Move to Fabric | Three old reports, each with a parity check, certification and retirement |
| Master data | Suggested duplicate clinic accounts and the data quality rules |
| Publish gate | One submitted report, checked against five publishing rules |
| Audit evidence | A log of completed actions and blocked publishes, newest first |

## Why it is built this way

- **Parity is compared row by row, not on the grand total.** The server matches each clinic, region or month across both sides. Before any merge, the rental report's grand totals agree while four rows differ. It compares only the figure each report shows, not the records behind it.
- **Certify, retire and publish are checked by the server.** It refuses certification without a passed parity check, retirement without certification, and publication while a publishing rule fails. The buttons stay clickable out of order, and there is no sign-in, so anyone can take these steps in the right order.
- **A similar name does not merge two accounts.** A merge needs a matching tax ID and a decision; the app does not merge by itself. The rule relies on the tax ID being right: two records with the same wrong ID could be merged.
- **Quality rules show their query.** Each of the three rules is one SQL query you can open on screen, with a score, an owner and a threshold. They report only: a low score does not block certification or publishing by itself.

![Parity table after the duplicate accounts are merged and the check passes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/certified-data-cutover/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: one static page] --> A[FastAPI app]
  A --> S[Store]
  S --> D[(SQLite in memory)]
  O[Old warehouse tables] --- D
  N[New lakehouse tables] --- D
  G[Seeded sample data] --> S
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, uvicorn |
| Data | SQLite in memory; parity figures and quality counts come from SQL |
| Screen | One static HTML page with inline script |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. No keys and no database server. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn cutover.api:app --port 8000
```

Then open http://localhost:8000. The folder also has a `Dockerfile` that serves on port 8080.

## Technical details

- **Stand-in platforms:** one SQLite database holds both the old warehouse tables and the new lakehouse tables. The app does not connect to Azure, Fabric or Power BI, and it has no semantic model files.
- **Shared state:** the app keeps one store in memory. Visitors to the live demo share it, and anyone can press **Reset sample data**. A restart also resets it.
- **Privacy:** there are no real records. Patients are numbered ids with invented wear hours. "Patient name" is only a field label on the submitted report.
- **Audit log:** the "Who" column is a label written into the code for each action, not a signed-in person. A refused merge, certification or retirement is not logged.
- **Publish gate:** it checks one built-in submission. You cannot upload your own.
- **Data:** built from a fixed seed, covering September to November 2026. Planted faults include duplicate clinic accounts, a repeated November load and a rental with no device serial.
- **Tests:** they include both parity failures and their fixes, the refused merge and the publishing gate.
- **Limits:** licence and capacity cost are not modelled.
