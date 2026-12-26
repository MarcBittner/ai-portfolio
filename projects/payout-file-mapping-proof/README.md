# Payout file mapping proof

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payout-file-mapping-proof-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

An engineer connects a new client's payment system to a platform. The client's file loads without an error,
but cents are read as euros and refunds count as sales. This tool compares the file with what the client was
really paid, finds the reading that fits, and lets the file into the ledger once.

**Live demo: [payout-file-mapping-proof-demo.tanglement.dev](https://payout-file-mapping-proof-demo.tanglement.dev)**

The files, merchants and amounts are invented.

![A payout file that parses but matches 0 of 6 payout totals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payout-file-mapping-proof/docs/screenshot.png)

## Try it

1. The first screen says **Do not load**: 0 of 6 payout totals match. Press **Find the reading that fits**.
2. It tries 288 readings. Two of them give the exact totals, but they post different rows. Look at transactions 70442 and 70443, both 40.00 EUR. **The question, ready to send** holds the text for the client.
3. Press **Client confirms** A, then **Load the file**. 31 rows are posted and 1 is left out. Press **Load it again**: 0 rows are posted and the balances stay the same.
4. Press **Take the next file**. The client has renamed the amount column, moved to decimals and added a new type. The file is stopped and the changes are listed.
5. Press **Find the reading that fits**, then **Load the file**. 22 rows are posted. 3 were already there from the first file and are not posted twice.

## What it does

| Part | What it does |
|---|---|
| The proof | Adds up the rows per day and currency, next to what the client was paid |
| The reading | What an amount, a type, a fee, a status and a repeat mean. Change a line and the proof runs again |
| Ask the client one question | Shows the rows in which two fitting readings differ, with a text to send |
| Ledger | Net payout per merchant and currency, after each load |
| Bring your own file | Takes your CSV and payout advice, as a file or pasted |
| Download the mapping contract | A JSON file with the reading, its proof and when to stop |

## Why it is built this way

- **The client's payout advice is the judge.** A reading passes when it gives the total for each day and currency, to the smallest unit. The limit: without an advice there is no proof, and an advice with a mistake blocks a good file.
- **A match is not enough when two readings match.** The search compares the rows each reading would post. If they differ, the load waits for the client's answer. The limit: it knows only the readings in its list, such as fees taken off or repeated orders dropped.
- **A second load posts no second row.** The transaction number is the primary key of the ledger. A row that comes back with another amount, day or currency stops the file. The limit: a client who reuses numbers needs another key.
- **A changed file is tried with the last reading first.** Missing columns are looked for again by name, and the page lists what changed, in the file and in the rules. The limit: a new word whose meaning is unclear has to be explained by a person.
- **An AI model may suggest columns, and code checks them.** The model gets column names and shapes such as `99.99.9999`. A column that does not exist, is used twice or holds the wrong kind of cell is refused. The limit: a plausible wrong column can pass this check, so the totals still have to match.

![Two readings that both match, and the two rows in which they differ](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payout-file-mapping-proof/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[React page, keeps the work] --> A[FastAPI]
  A --> R[reading.py: what the columns mean]
  A --> S[search.py: tries each reading]
  S --> R
  A --> L[ledger.py and schema.sql: proof and load in SQLite]
  A -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic, httpx |
| Proof and ledger | SQL in SQLite, in memory for each request |
| Page | TypeScript, React 18, Vite |
| AI | Optional OpenAI-compatible gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/payout-file-mapping-proof
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn fileproof.main:app --port 8080
```

Then open http://localhost:8080. The same in one container, for a client's own machine:

```bash
docker build -t payout-proof .
docker run --rm -p 8080:8080 --memory 256m payout-proof
```

## Technical details

- **Privacy:** your files and loads stay in your browser's local storage. The page sends them with each request, and the server does not store them.
- **Model:** set `LLM_GATEWAY_URL`, and `LLM_MODEL` and `LLM_API_KEY` if your endpoint needs them. Without a model, a word list in German and English matches the columns.
- **Limits:** CSV up to 3,000 rows and 800 KB, 8 loaded files, currencies from a fixed list.
- **Not included:** sign-in, a lasting ledger, file transfer, exchange rates, other formats such as XML.
