# Ad Supplier Feed Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ad-supplier-feed-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A media agency gets a file from each advertising supplier every morning. If a wrong file is loaded,
the client's report is wrong too. This desk checks each file, loads the ones that pass, and says what
is wrong with the rest.

**Live demo: [ad-supplier-feed-desk-demo.tanglement.dev](https://ad-supplier-feed-desk-demo.tanglement.dev)**

All suppliers, clients and figures are invented.

![The morning's six files: two loaded, three held and one late](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-supplier-feed-desk/docs/main.webp)

## Try it

1. Press **Reset the morning**. The line at the top reads "2 loaded, 3 held, 1 late". **Paid social** is open: its spend is 89.6 times a usual day.
2. Press **Draft note to supplier**. You get a message that describes the fault. It is a draft and is not sent.
3. Press the button that starts with **Apply fix and rerun**. The file is loaded and the client totals go up. Press **Rerun the load**: the warehouse had 18 rows for the day and still has 18.
4. Select **Programmatic display**, then **Retail media**, and press **Apply fix and rerun** on each. Select **Connected TV** and press **Receive the late file**. Now 6 files are loaded.
5. Open **Runbook** to read the agreed columns, the checks, the fixes and the warehouse SQL.

## Screens

| Screen | What it does |
|---|---|
| Deliveries | The six files with status and reason, the checks behind each one, client totals and a job log |
| Runbook | What suppliers agreed to send, the five checks, the three fixes and the SQL that loads the data |

## Why it is built this way

- **A held file adds no rows to the warehouse.** The load runs after the five checks have passed. Limit: rows from an earlier good version of the same day's file stay where they are.
- **A rerun does not count twice.** The load matches on day, supplier, client, campaign and placement. A row that is already there is updated. Limit: if a corrected file has fewer rows than the first one, the extra old rows are not removed.
- **A fix is chosen by a person, then checked again.** The page proposes one of three named fixes. After the press, the file goes through the checks from the start. Limit: a missing column with an unknown name is held without a proposed fix.
- **A file is compared with the supplier's own totals and with its history.** Row count and spend have to match the totals sent along (spend to within 1), and spend has to be within 3 times a usual day. Limit: a mistake that is also in the totals passes when it is smaller than that. A file with doubled spend and matching totals was loaded.

![A held file with the failed checks and the rows that caused them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-supplier-feed-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Supplier file] --> C[Column check in Python]
  C --> R[Raw table, as text]
  R -->|staging SQL| S[Clean table]
  S --> K[Four check queries]
  K -->|pass| M[MERGE into the warehouse table]
  K -->|fail| H[Held, with the rows found]
  M --> D[(DuckDB in memory)]
  B[Page in the browser] --> A[FastAPI app] --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, served by Uvicorn |
| Page | Plain HTML and JavaScript, no build step |
| Warehouse | SQL in the BigQuery dialect, translated by sqlglot and run on DuckDB |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. Start in the repository root, then open <http://localhost:8080>.

```bash
cd projects/ad-supplier-feed-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn feeddesk.api:app --port 8080
```

## Technical details

- **Warehouse SQL:** the files are in `src/feeddesk/sql`. They have not been run on BigQuery itself. The translation drops the settings for partitions and clusters.
- **Cleaning:** the staging SQL trims spaces and fixes lower case in campaign codes. One sample file needs this and the page says how many rows were cleaned.
- **Usual day:** the average spend of that supplier over the 13 days before.
- **Data:** the sample comes from a fixed seed per supplier and day, so a reset brings back the same morning.
- **Privacy:** there is no sign-in. The warehouse lives in memory, is shared by everyone who has the page open, and starts over on a restart.
- **Known gaps:** a file with a header and no rows, or with a row that is cut off, makes the load fail with an error instead of being held. A client name that does not exist and a file dated the day before are not noticed.
- **Tests:** the state of the morning, each fault with its fix, the rerun, the late file, refused actions, that the SQL parses, and the reset.
- **Not included:** real supplier connections, uploads, a scheduler, and sending the note. No language model is called.
