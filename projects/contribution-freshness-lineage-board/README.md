# Contribution data board: fresh, right and private

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://contribution-freshness-lineage-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Payroll money on its way to retirement accounts must arrive on time, add up to the cent and
keep personal details private. This app runs a simulated hour of that data, lets you break it,
and shows what the safeguards change.

**Live demo: [contribution-freshness-lineage-board.demo.tanglement.ai](https://contribution-freshness-lineage-board.demo.tanglement.ai)**

All employers, participants and numbers are invented.

![A redelivered payroll batch, with more money in the warehouse than in the ledger](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contribution-freshness-lineage-board/docs/main.webp)

## Try it

1. The page opens on a payroll vendor sending a batch twice, with the warehouse off from the ledger.
2. Press **Triage this run**. A model names the cause, and code accepts or rejects it against the data.
3. Tick **Safeguards on**. The repeats are ignored and the totals match to the cent.
4. Untick it and press **Month-end: events arrive four times faster**. The loader falls behind its 5 minute promise. Tick the box again and it keeps up.
5. Untick it, press **Upstream adds a beneficiary SSN column**, then tick it again. The column goes from readable to held. Then press **Show me participants and their SSN**.

## What it does

| Part | What it does |
|---|---|
| Pick what goes wrong | A normal hour, a repeat batch, a loader crash, a surge or a new column |
| What happened | Money against the ledger, duplicates, delay and leaks, with a delay chart |
| Ask a model what is wrong | A cause checked against the measurements |
| Where personal data goes | Each column's class and what each role sees |
| Let an AI agent query it, within limits | A question, a role and a short list of queries |

## How the AI is kept honest

- **A named cause is checked.** The model sees three measurements, and its cause is accepted only if code reaches the same one. Limit: its explanation sentence is shown unchecked.
- **The model only picks a query.** It chooses from a fixed list of read-only queries, and code masks the rows by role. Limit: the role is picked, not verified, and with safeguards off the new column is not masked.
- **Repeats are dropped by event id.** With safeguards on, a redelivered or replayed event is written once. Limit: this is a simulation in memory, not a real database.
- **With safeguards on, the loader adds tasks as work piles up.** Limit: the surge has one fixed shape, so this shows the idea, not capacity planning.
- **A new unclassified column is held.** With safeguards on it stops at the event log and is withheld from each role. Limit: only the one scripted column is modelled, and nothing in the app classifies it.

![The beneficiary column held at ingest, with what each role sees](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contribution-freshness-lineage-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Pipeline simulation]
  A --> L[Column classes and masking]
  P --> T[Triage check]
  L --> T
  A -->|name a cause| G[Chat-completions gateway]
  G --> T
  A -->|pick a query| G
  G --> Q[Read-only queries]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Pipeline | Python, one step per minute, rebuilt from a fixed seed |
| Model | Optional, through a gateway |
| Data | No database |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/contribution-freshness-lineage-board
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn contribboard.api:app --port 8080
```

Open http://localhost:8080. To use a model, set `LLM_GATEWAY_URL` first. The request carries no API key and no model name, so the gateway must supply them. Without it, rules answer and the page says so.

## Technical details

- **Flow:** payroll event log, loader, warehouse table, daily model, recordkeeper feed.
- **Privacy:** a question over 300 characters is refused, and an accepted one goes to the gateway. The page sends a random id with it. The masking tokens are for show and are not cryptographic.
- **Without a model:** triage returns the cause the code found, and keywords choose the query.
- **Refusals:** a question with delete, drop, truncate, update or insert as a word is refused, as is a made-up tool name.
- **Limits:** there is no real queue, warehouse or autoscaler. A badly shaped model reply can return a server error.
