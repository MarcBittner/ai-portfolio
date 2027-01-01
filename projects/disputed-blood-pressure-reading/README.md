# Two records, one blood pressure reading: which may count?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://disputed-blood-pressure-reading-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A clinic's own record says a patient's blood pressure was 128/82. A specialist's record of the same reading says 182/82.
This page holds that reading, asks a nurse, and shows whether today's quality report may count the patient.

**Live demo: [disputed-blood-pressure-reading-demo.tanglement.dev](https://disputed-blood-pressure-reading-demo.tanglement.dev)**

The practice, the patients, the staff and all figures are made up.

![One patient's timeline with a held reading, the nurse's question and the quality number](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/disputed-blood-pressure-reading/docs/screenshot.png)

## Try it

1. Press **Build her timeline** for Marisol Vance. The top sentence says one of 11 values is held back. The number reads 67 or 68 of 96 patients.
2. On the yellow line, open **Show both numbers**. Under **What the doctor sees**, the page says to measure today.
3. Press **The outside record is right**. The line shows 182/82, the doctor's view shows it, and the number reads 67 of 96.
4. Press **Undo**. The question returns, and the number is a range again.
5. Choose **Keisha Bramwell** and press **Build her timeline**. Two readings five minutes apart both stay. An emergency reading is shown, and a withdrawn record has no value.

**Show me in 4 steps** leads through steps 1 to 4. **Reset sample data** restores the first visit.

## What it does

| Part | What it does |
|---|---|
| Timeline | Up to 12 values with time, source and **How it got here** |
| Nurse's question | Practice's record, outside record, or measure again |
| Doctor's view | Latest pressure and any dispute |
| Quality number | A range while an answer is missing, also as a CSV file |
| Error count | How often the rules are wrong |

## Why it is built this way

- **Rules decide, and each says why.** Same reading, two readings, newer version or disagreement. What the rules cannot settle goes to a person. No model is needed.
- **Identity comes before the measure.** The measure takes a day's lowest numbers. On two copies of one reading that would quietly choose 128/82.
- **One definition.** Only `bp_control.sql` compares with 140 and 90, and a test checks it. Its contract is enforced, and a failing dbt test blocks the number.
- **An answer deletes nothing.** The wrong record gets a new version marked entered in error, with a Provenance record of who, when and why.
- **Both errors are shown.** On 100 pairs that did not set the limits, 1 of 19 real disagreements slipped through and 1 of 81 harmless pairs went to the nurse. Two more got the wrong answer.

![The held line with both numbers and the doctor's warning](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/disputed-blood-pressure-reading/docs/detail.png)

## Who runs it this way

These public sources shaped the design:

- [Federal blood pressure measure CMS165](https://ecqi.healthit.gov/ecqm/ec/2026/cms0165v14): under 140/90 at the latest reading, lowest numbers when a day has several, no emergency readings, devices that send readings accepted. The page's measure is a small version of it.
- FHIR R4: [statuses](https://hl7.org/fhir/R4/codesystem-observation-status.html), [Provenance](https://hl7.org/fhir/R4/provenance.html), [blood pressure as one record with two parts](https://hl7.org/fhir/R4/bp.html), [a Task with an owner](https://hl7.org/fhir/R4/task.html).
- Medplum [keeps every version](https://www.medplum.com/docs/fhir-datastore/resource-history) of a record and can [sync to Redshift](https://www.medplum.com/docs/analytics/redshift).
- dbt [model contracts](https://docs.getdbt.com/docs/mesh/govern/model-contracts) and [test severity](https://docs.getdbt.com/reference/resource-configs/severity).
- The [National Heart, Lung, and Blood Institute](https://www.nhlbi.nih.gov/health/high-blood-pressure/symptoms): above 180/120 needs medical attention. Warning when either number is above its limit is our own cautious choice.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> F[FHIR R4 records, checked by fhir.resources]
  F --> R[rules.py: one reading or two]
  R --> D[(DuckDB)]
  D --> M[dbt: staging, readings, bp_control]
  M --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, one HTML page |
| Records | FHIR R4 JSON, validated with the R4B models of `fhir.resources` (it has no separate R4 set) |
| Data | dbt-core with dbt-duckdb, run on every press |
| Tests | pytest, ruff |

The page does not run the tools below. This is where each part would sit:

| Tool | Place |
|---|---|
| Medplum | FHIR records and versions |
| Airbyte | Outside feeds |
| Redshift | Where dbt runs |
| Airflow | Starts the run |
| Tableau | Reports |

## Run it

Needs Python 3.11.

```bash
cd projects/disputed-blood-pressure-reading
python3.11 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m heldreading.app
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no free text, no uploads; each visitor's answers stay in memory for up to an hour.
- **Limits:** someone else using the home cuff, a wrong number with a wrong time, or a wrong number both records repeat can pass.
- **Rounding:** up to 3 mm Hg apart, and at most 1 minute, counts as one reading, so 139 and 141 pass as one.
- **Data:** 96 made-up adults with high blood pressure. Pregnant patients are left out entirely, because other limits apply and the measure excludes them.
- **Pairs:** the generator wrote down each pair's truth before the rules existed; the mix of cases is our own, not a measured rate.
- **Tests:** traps, answers, undo, warnings, blocking checks, visitor separation.
- **Assumptions:** one practice clock (US Eastern), and a nurse who can check the paper or device.
- **Left out:** patient matching, diagnosis, risk scores, other measures, sign-in and real uploads.
- **Main choice:** fixed rules and a person; the option not taken was a scored or model-written judgement.
- **Ten times the size:** dbt runs on a schedule in a warehouse, only changed patients are rebuilt, and presses no longer wait in one queue.
- **Legal:** nothing real is held. Real records would be US protected health information, which patients may ask to [amend](https://www.law.cornell.edu/cfr/text/45/164.526). This is not a medical device and claims no compliance.
