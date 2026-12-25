# Oncology extraction quality control

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://oncology-extraction-qc.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Software can read pathology reports and cancer doctors' notes and pull out the diagnosis,
stage and test results. Someone has to decide whether that output is good enough to send to
a client. This desk measures each field, shows the source page and drafts the report.

**Live demo: [oncology-extraction-qc.demo.tanglement.ai](https://oncology-extraction-qc.demo.tanglement.ai)**

All patients and records are invented. Visitors share one set of review decisions.

![Accuracy by field and the discrepancy list beside a highlighted source page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/oncology-extraction-qc/docs/main.webp)

## Try it

1. Press **Reset demo**. The December batch reads HOLD, and weak figures in the accuracy table are red.
2. Under the discrepancies, select patient P-12009, field HER2 status. The extractor said Positive. The highlighted line says 2+ with FISH not amplified, which is negative.
3. Press **Extractor wrong: use the reference value**, then **Withhold all open critical values**. The batch reads RELEASE, and **Download CSV** and **Open FHIR bundle** become usable.
4. Press **Compare candidate with current**. The candidate fixes many values, but the screen says it should not ship yet and lists what it broke.
5. Press **Write client report**. It gives accuracy with 95% intervals, the drift against July to September and the limitations.

## What it does

| Part | What it does |
|---|---|
| Accuracy by field | Recall, precision and value accuracy, with a 95% interval on accuracy |
| Discrepancies to resolve before release | Lists mismatches and highlights the source text where a value was found |
| Drift by month | Compares each month with July to September |
| Test a candidate fix | Compares two rule sets value by value on all six batches |
| Client report and exports | A written report, a CSV file and a FHIR bundle |

## Why it is built this way

- **A held batch cannot be exported.** It is held while a diagnosis, stage or biomarker discrepancy is unreviewed. ECOG and first therapy mismatches do not hold it, and can be exported unreviewed.
- **Missed and wrong values are counted apart.** Recall shows what was not found. Value accuracy is measured on what was found, so a high figure can hide many misses.
- **Extracted values point back to the page.** The extractor records document, page and character position. A value taken from the reference by a reviewer carries none.
- **A fix is compared value by value.** A better total can hide values that were right before and are wrong now. The check needs reference values for both runs.

![The candidate comparison listing what it fixed and what it broke](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/oncology-extraction-qc/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Seeded record generator] --> E[Rule-based extractor]
  G -->|reference values| Q[Quality desk]
  E --> Q --> D[(SQLite in memory)]
  Q --> A[FastAPI app] --> B[Web page]
  A --> X[Report, CSV, FHIR]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Data | SQLite in memory |
| Page | One static HTML file with inline scripts |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/oncology-extraction-qc
pip install -e '.[dev]'
pytest -q
uvicorn oncoqc.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Extractor.** A small set of text rules with planted weaknesses, standing in for a model. The app uses no language model.
- **Records.** A seeded generator makes 40 patients a month for six months, with the reference values. A faxed source with other wording appears in November and causes the drift.
- **Counts.** Recall, precision and accuracy are counted with SQL. Intervals are Wilson 95%.
- **Drift alarm.** A field alarms when the latest month is more than 5 points under its baseline and the top of its interval is under it too.
- **State.** Review decisions are kept in memory and reset on restart.
- **FHIR.** A plain bundle of observations with text codes. It has not been checked against a profile.
- **Not included.** Sign-in, a second reader, agreement scores, PDF or image input.
