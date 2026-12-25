# Hospital Feed ETL Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hospital-feed-etl-pipeline-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

Hospital systems turn callers away when they are busy, send the same message twice, and now and then
send a broken one. This pipeline collects admission and lab messages from three hospitals, loads each
good message once, and keeps the broken ones aside with the reason.

**Live demo: [hospital-feed-etl-pipeline-demo.tanglement.ai](https://hospital-feed-etl-pipeline-demo.tanglement.ai)**

The hospitals, patients and results are invented.

![36 events loaded from three hospitals, with retries and broken messages listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hospital-feed-etl-pipeline/docs/main.webp)

## Try it

1. Press **1. Run against flaky hospitals**. The counters show 36 events in the table, 6 quarantined, 3 duplicates skipped and 3 retries. The log names the hospital behind each retry.
2. Press **2. Run again (no reset): nothing double-loads**. **Inserted this run** shows 0 and the table stays at 36.
3. Press **3. Crash mid-page, then recover**. A load breaks off halfway through a page. **Rolled back** shows 1, the page is read again, and the table ends at 36 once more.
4. Press **Clean feeds** to compare: 36 events, no retries and an empty quarantine.

## What it does

| Part | What it does |
|---|---|
| What happened | The log of the run: each retry, and the page that was undone |
| Events in table | Eight counters, from pages loaded to duplicates skipped |
| Loaded events | The first 12 rows, with patient number, date, test code and value |
| Quarantined messages | Each message that was refused, with the hospital and the reason |

## Why it is built this way

- **A page is loaded as one unit.** Its rows, its refused messages and the bookmark for the next page are saved in one transaction. If a write fails, the page is undone. After the simulated crash it is read again. Limit: a real database error ends the run. The table lives in memory, so a real stop of the server empties it.
- **A repeated message is counted once.** The message control ID is the key of the table, so a second copy is skipped. Limit: the first copy wins. A correction sent under the same ID is dropped, and so is a message from another hospital that happens to use the same ID.
- **A busy or absent hospital is tried again.** The pipeline makes up to five attempts and doubles the wait after each one, starting at 0.05 seconds. Limit: if the fifth attempt fails, the run stops with an error. Pages loaded before that stay loaded.
- **A broken message is kept with its reason.** It lands in quarantine and the rest of the page goes on. Limit: the checks are basic. A date in month 13 is accepted, and of a lab message with several results the first one is loaded and the others are left out without a warning.

![A crash in the middle of a page, undone and read again](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hospital-feed-etl-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  H[Three simulated hospital feeds] --> F[Fetch: one task each, rate limit, retries]
  F --> P[hl7.py: read and check]
  P -->|good| T[One transaction per page]
  P -->|refused, with reason| T
  T --> S[(SQLite in memory)]
  B[Page in the browser] --> A[FastAPI app] --> F
  S --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, served by Uvicorn |
| Pipeline | asyncio tasks, a semaphore and a token bucket |
| Data | SQLite in memory: events, quarantine and checkpoint tables |
| Page | One HTML file with its script inside, no build step |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. Start in the repository root, then open <http://localhost:8080>.

```bash
cd projects/hospital-feed-etl-pipeline
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn hl7etl.api:app --port 8080
```

## Technical details

- **Messages:** two HL7 v2 types, `ADT^A01` for admissions and `ORU^R01` for lab results. Other types go to quarantine.
- **Rate limit:** 40 calls a second with bursts of 4, shared by the three hospitals. Tests pass in their own clock, so they prove the limit without waiting.
- **Bookmark:** a run starts at the page after the last one it read. A message added later to a page that was already read is missed.
- **Privacy:** there is no sign-in. The table is shared by everyone who has the page open, and the buttons other than the second one start it empty.
- **Tests:** reading and refusing messages, the growing wait, the rate limit, the flaky run, the second run, the crash, and the API.
- **Not included:** a connection to a real hospital system, a database on disk, a scheduler, and other message types. No language model is called.
