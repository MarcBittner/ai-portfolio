# Stream-to-lake ingest and quality desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stream-lake-ingest-quality-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A data team collects events from a messaging product and must keep its tables correct while
workers fail. This page lets you load invented events, break a worker, watch the backlog drain
and then query the result.

**Live demo: [stream-lake-ingest-quality-desk-demo.tanglement.ai](https://stream-lake-ingest-quality-desk-demo.tanglement.ai)**

All accounts and events are invented.

![Six partitions with their committed offsets and the counts of stored and rejected events](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stream-lake-ingest-quality-desk/docs/main.webp)

## Try it

1. Press **Reset**, then **Produce 2,000 events (with defects)**. Six partitions fill and total lag shows as over the target of 300.
2. Press **Run consumers until lag is 0**. The stored rows, dropped duplicates and rejected events appear, with the reasons for rejection.
3. Press **Reset**, produce again, press **Run 2 rounds**, then **Crash worker 0** and run the consumers until lag is 0. "Re-read after crash" shows 100, and the stored row count matches step 2.
4. Press **Bring worker 0 back**, then **Scale to 6 workers**. The partitions are reassigned and the log says so.
5. Press **Why events were quarantined** to query the rejects. Then type `DELETE FROM silver` in the box and press **Run SQL**. It is refused.

The demo is shared, so another visitor's clicks can change the numbers.

## What it does

| Part | What it does |
|---|---|
| Load the stream and drain it | Produces events, runs the consumers, shows lag and offsets for each partition |
| Break a worker | Runs two rounds, crashes or returns worker 0, scales to six workers, shows a log |
| Query the lake | Four ready queries and a box for your own SQL over the stored and rejected events |

## Why it is built this way

- **The stored table keeps one row per event id.** An offset is committed after the batch is written, and the event id is the primary key. The limit: a rejected event that is read again is written to the reject table again.
- **Rejected events are recorded.** For each one the id, partition, offset and reason are stored. The reasons are a missing field, bad units, or a time more than 2 days behind the newest event seen. There is no button to replay them.
- **The SQL box is for reading.** It refuses anything that does not begin with SELECT or WITH, and a second statement. SQLite is set to read-only while the query runs. It returns up to 200 rows. A semicolon inside quoted text is refused too.
- **Lag is shown for each partition and as a total.** The total is compared with a target of 300 events.

![The worker log after a crash, with the events read again](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stream-lake-ingest-quality-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Seeded producer] --> S[6 partitions]
  S --> C[Consumer group]
  C --> K{Checks}
  K -->|pass| L[(silver table)]
  K -->|fail| Q[(quarantine table)]
  B[Browser page] --> A[FastAPI]
  A --> C
  A -->|read-only SQL| L
  A -->|read-only SQL| Q
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 and FastAPI |
| Screen | One static HTML page with inline scripts |
| Data | SQLite held in memory |
| Stream | A partitioned log written in Python, held in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder.

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/uvicorn lake_desk.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Stream:** the producer is seeded and keys events by account into 6 partitions. With defects on, it adds repeated events, bad units, missing accounts and late timestamps.
- **Consumers:** batches of 50 events. This is one program that plays the part of several workers. No message broker is used.
- **State:** held in memory. A restart or **Reset** clears it, and visitors to the demo share it.
- **Privacy:** there is no sign-in and the data is invented.
- **Tests:** they cover a clean run, the split into stored, repeated and rejected events, a crash before commit, partition ownership, the lag target and refused writes.
- **Not included:** cloud storage, a real query engine and access control.
