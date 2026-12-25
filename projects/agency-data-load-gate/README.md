# Monthly data load gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agency-data-load-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)](https://pandas.pydata.org/)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

A public agency receives inspection results every month. A bad file that slips through gives
analysts wrong numbers. This app checks each delivery, sets rows that fail its rules aside with the reason,
and holds back the published table when too much is wrong.

**Live demo: [agency-data-load-gate-demo.tanglement.dev](https://agency-data-load-gate-demo.tanglement.dev)**

All facilities, inspections and people are invented.

![A held delivery with the reason for each failed row](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agency-data-load-gate/docs/main.webp)

## Try it

1. Open the page. The **May delivery (bad values)** run is already there and reads Held: 18 of 120 rows failed. **Quarantined rows** gives a reason for each.
2. Type a name in **Your name** and a reason in **Reason for release**, then press **Release with sign-off**. The run is published, and **Audit trail for this run** shows who released it and why.
3. In **Delivery** choose **April delivery (vendor renamed two columns)** and press **Run load**. It is held at `enforce_schema`. Press **Apply approved mapping** to load it.
4. In **Published feature table**, press **Show source rows** on a facility to see the file lines behind its numbers.
5. Press **Download CSV** for the table. Further down, **Inspector notes, structured and redacted** shows the free-text notes with contacts masked.

## What it does

The app is one page with these parts.

| Part | What it does |
|---|---|
| Delivery | Picks a month and shows how far its run got through four stages |
| Quarantined rows | Failed rows with their file line and the first rule they broke |
| Published feature table | One row per facility with a passing row, with a CSV download and the source lines |
| Inspector notes, structured and redacted | Follow-up days, whether it was fixed on site, and the masked note |
| Audit trail for this run | The run's log lines, including any release |

## Why it is built this way

- **More than 5% failed rows holds back the feature table.** A file that broken may mean the sender changed something. The limit: at 5% or under, the passing rows are published without anyone signing, and the threshold is one fixed number.
- **A renamed column stops the load until the shown mapping is applied.** The mapping is proposed from a list of two known renames, and the page shows it before applying. The limit: another rename gets no proposal, and applying a mapping records no name.
- **Releasing a batch with too many failed rows takes a name and a reason.** On the page, both then show in the audit trail. The limit: there is no sign-in, so the name is whatever was typed, and the trail is not saved after the response.
- **Published rows trace back to file lines.** Each facility row can list the passing lines it was built from. The limit: the lines come from a fresh run of the same invented file, not from a stored copy.

![The published table with the source lines of one facility](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agency-data-load-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[ingest_raw] --> S[enforce_schema] --> Q[check_quality] --> P[publish_curated]
  R[(SQLite facility registry, in memory)] --> Q
  R --> P
  D[sample.py: invented deliveries] --> I
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, one HTML page |
| Load | pandas and NumPy |
| Facility registry | SQLite, built in memory |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agency-data-load-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn loadgate.api:app --port 8080
```

Open port 8080 on your machine.

## Technical details

- **Row rules:** a repeated inspection id, a facility that is unknown or closed, a date that is outside the month, a score that is empty, not a number or outside 0 to 100, and a violations value that is empty, not a number or below zero.
- **Schema check:** looks for missing columns. Extra columns do not stop a load.
- **Held batches:** the run returns no feature table and the CSV address answers 409. A batch held for failed rows still lists them.
- **Redaction:** masks phone numbers written like 555-201-4418, simple email addresses, and names written like J. Ortiz that do not follow a number. Other spellings can pass through, in whole or in part.
- **Privacy:** a typed name and reason are sent to the server and appear in the CSV address. The server logs the delivery, status, count and time, and the web server may log addresses.
- **Pipeline files:** `azure/adf-pipeline.json` describes the same four stages and `azure/curated.sql` a target table. The app uses neither.
- **Tests:** they cover the hold and release rules, the mapping, source line totals, redaction, the refused download and the stage names.
- **Not included:** file storage, a trained model, sign-in and saved run history.
