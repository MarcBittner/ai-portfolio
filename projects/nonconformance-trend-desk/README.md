# Nonconformance Trend Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://nonconformance-trend-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A quality engineer in an aerospace shop has hundreds of nonconformance reports and needs to
know which problem is getting worse, where it comes from and what fixed it before. This app
groups the reports, flags the rising group and shows closed records like it.

**Live demo: [nonconformance-trend-desk-demo.tanglement.dev](https://nonconformance-trend-desk-demo.tanglement.dev)**

The parts, records and fixes are invented.

![The weekly chart and recurring issues](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nonconformance-trend-desk/docs/main.webp)

## Try it

1. Read the chart at the top. Red points are weeks above the upper control limit.
2. Under **Recurring issues**, press **Investigate** on the first row, marked Rising. You see its own chart, the part, revision and station it concentrates on, and what closed similar records.
3. Press **Draft investigation report**. A text draft appears, citing record numbers and leaving the root cause for you to confirm.
4. In **Describe the finding**, keep the sample sentence and press **Find similar records**. A closed record about an oversize hole appears with its corrective action.
5. Under **Data and model checks**, read which four records were held back and why, then press **Export clean records (CSV for Power BI)**.

## What it does

| Part | What it does |
|---|---|
| Findings per 100 units built, by week | A u chart of the accepted records, with its upper control limit |
| Recurring issues | Groups of similar findings, with recent and prior counts, open count and part |
| Investigation | One group's chart, where its records concentrate (recent ones when there are any), earlier fixes, latest records and the draft |
| New finding: has this happened before? | Searches closed records for a finding of 3 to 600 characters |
| Data and model checks | Held-back records with reasons, the group count and its score |

## How the AI is kept honest

The models are word weighting and k-means clustering. No language model is used.

- **The control limit is based on the first 16 weeks.** Findings are counted per units built, so each week's limit also depends on that week's units. The limit of this: if those first weeks were already bad, it sits high.
- **Records are checked before analysis.** A record with an unknown part or an unreleased revision is held back with its reason, as is a second copy of a record number. The sample record with no description is held back too. The limit: station, supplier, dates and what a description says are not checked.
- **Earlier fixes come from closed records.** One is quoted per distinct corrective action, up to three, above a similarity floor. With none, the page says to treat the finding as new. The limit: matching is by shared words. "Harness connector housing cracked" returns a crimp height fix.
- **The draft report is assembled from records.** Counts, concentration, causes, actions and record numbers are filled into a fixed outline. The limit: a quoted cause comes from a similar record and may not apply, which the draft tells you to check.
- **Groups are a starting point.** The app tries three to eight groups and keeps the number with the best silhouette score. The limit: a group is a cluster of wording and part numbers, not a proven common cause.

![An investigation of the rising issue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nonconformance-trend-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[data.py: seeded records and part list] --> S[(SQLite in memory: part list check)]
  G -->|weekly builds| D
  S --> D[analysis.py: chart, groups, search, report]
  B[Browser page] --> A[FastAPI app]
  A --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, uvicorn |
| Analysis | pandas, NumPy, SciPy and scikit-learn |
| Part check | SQLite in memory |
| Page | HTML, CSS and plain JavaScript with an SVG chart |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
pip install -e ".[dev]"
pytest
uvicorn ncrdesk.app:app --port 8080
```

Then open http://localhost:8080. The API description is at `/docs`.

## Technical details

- **Rising:** a group is marked Rising when at least two of its last 12 weeks are above its limit and the last 12 weeks hold more findings than the 12 before.
- **Data:** generated from a fixed seed at start, over 52 weeks, with a rising drill-hole problem planted in it.
- **Privacy:** the app's code does not store the text you type.
- **Tests:** held-back records, the planted rising issue, similar-record search, the report and the export.
- **Not included:** reading scanned documents, a real part system, sign-in. No accuracy figure is claimed, since the records are invented.
