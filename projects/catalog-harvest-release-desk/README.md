# Catalog harvest release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://catalog-harvest-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A public data catalog is refilled every night from other teams' systems. When a night brings fewer
records, a plain sync deletes the rest, even if the read stopped early or the source only renamed them.
This desk works out what really happened and publishes only what the evidence supports.

**Live demo: [catalog-harvest-release-desk-demo.tanglement.dev](https://catalog-harvest-release-desk-demo.tanglement.dev)**

All sources, datasets and link counts are invented.

![36 datasets look deleted, because the read was cut short](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/catalog-harvest-release-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The **Earth observation archive** sent 60 of 96 records. A plain sync removes 36 datasets. This desk removes 0.
2. Press **Harvest again**. The read goes on from page 4 and is now complete. One dataset is removed after two nights missing, another waits. Press **Publish 6 changes**.
3. Open **Planetary science archive**. 13 datasets look deleted, but 11 only changed identifier. Under **Questions for you**, press **Same as pa.mars.0046.v2**.
4. Press **Approve public** with the box empty. It is refused until you write who approved it. Then press **Publish 13 changes**, or 14 if you approved.
5. Under **Find a dataset by any identifier**, press **Find**. The old identifier `urn:planetary:0001` still leads to the same page. **Undo** under **Releases** takes the release back.

## Screens

| Screen | What it does |
|---|---|
| **Tonight's harvest** | Three sources, what a plain sync would do beside what this desk lets out, questions, reasons, the read log, a note to the source team, removal rules, releases and undo |
| **Check your own file** | Runs the same rules on two `data.json` files you paste. Nothing is stored |

**Break the source on purpose** offers the faults each connector can meet, such as a file cut off during upload. **Harvest again** then runs with that fault.

## Why it is built this way

- **Absence counts only after a complete read.** Each source states how many records it holds. The desk counts distinct identifiers, so a row sent twice cannot hide one that was skipped.
- **A new identifier is not a new dataset.** Records match by DOI, or by title words, file name, period and area. A different number in the title, such as a revision, always goes to a person. The page keeps its permanent id.
- **Closing access never waits, opening always does.** A restriction is applied during the harvest, even if the rest of the row is invalid. Wider access needs a written approval, also when the dataset returns under a new identifier.
- **A bad row never replaces a good one.** Invalid, older and doubled rows are held, and the note to the source team names the field to fix.
- **You publish exactly the plan you saw.** Each plan has a fingerprint. If the data, answers or rules changed since, publishing is refused and the current plan is shown.

![Renamed datasets matched, and one question left for a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/catalog-harvest-release-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  A[Paged REST API] --> C[Connectors]
  S[File drop with manifest] --> C
  D[(Source database)] --> C
  C -->|rows and proof of completeness| R[Rules]
  L[(Live catalog, SQLite)] --> R
  R -->|plan| P[Publish or undo]
  P --> L
  L --> J[public data.json]
  F[Your own files] --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Reading sources | httpx for the API, checksummed JSON lines for the drop, SQL for the database |
| Data | SQLite with foreign keys, one transaction per release |
| Page | HTML, CSS and JavaScript, no build step |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11.

```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn harvestdesk.main:app --port 8080
```

The same rules run as a pipeline step. It exits with 0 when the harvest can go out as is, 3 when someone should look, and 2 when a file cannot be read:

```bash
python -m harvestdesk.gate live.json new.json --declared 96
```

## Technical details

- **Privacy:** pasted files are checked in memory and never written. There is no sign-in, and visitors share the sample data.
- **Sources:** all three run inside the app. The API is called through httpx without a network. The drop is a local folder laid out like a bucket prefix, not a real S3 client.
- **Format:** the main required DCAT-US 1.1 fields are checked, not the whole schema. `/data.json` lists public records, and restricted ones without their files. Non-public records stay out.
- **Limits:** 500 datasets and 1 MB a file. The matching weights were set by hand and are not tuned on real catalogs.
- **Undo:** it skips datasets that changed after the release. Automatic restrictions cannot be undone.
- **Restart:** the sample data is rebuilt at every start.
- **Tests:** hand-worked cases for the rules, every fault and its recovery, simultaneous publishing and unreadable files.
- **Not included:** a scheduler, user accounts, and sending the note. You copy it.
