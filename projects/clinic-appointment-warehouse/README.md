# Clinic appointment warehouse: join every clinic's feed and see who will miss their visit

[![Live demo](https://img.shields.io/badge/live-demo-0b6e8a)](https://clinic-appointment-warehouse-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License](https://img.shields.io/badge/license-proprietary-lightgrey)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![DuckDB](https://img.shields.io/badge/DuckDB-SQL-fff000)
![scikit-learn](https://img.shields.io/badge/scikit--learn-f7931e)

A healthcare group that takes on clinics gets appointment data in as many shapes as it has clinics. This app
brings them into one warehouse, shows which rows it refused and why, and ranks the upcoming visits most
likely to be missed.

**<https://clinic-appointment-warehouse-demo.tanglement.dev>**

All patients, clinicians and clinics are invented.

![Pipeline screen: rows received, loaded, quarantined and superseded for each clinic](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinic-appointment-warehouse/docs/pipeline.png)

## Try it

1. Open the page. Under **Does every row add up?** three clinics each show **balances**. **Quarantined rows** says why rows were refused.
2. Press **Load the late North file**. North's **Received** and **Superseded** rise, **Loaded** stays the same, and **No-shows recorded** goes up because outcomes were corrected.
3. Open **New source** and press **Propose a column mapping**. Seven fields are tested on every row. Change the **appt_at** column to **Entered**: a test fails and **Approve and load into the warehouse** is disabled.
4. Change it back to **Slot** and press **Approve and load into the warehouse**. 900 appointments join.
5. Open **No-show risk** for the call list, then **Reminder A/B test** for the difference between the two reminder texts.

## Screens

| Screen | What it does |
|---|---|
| Pipeline | Reconciles received rows against loaded, quarantined and superseded, per clinic |
| New source | Proposes a column mapping for an unmapped export and tests it before loading |
| Warehouse | Runs three SQL reports on the star schema and shows the SQL |
| No-show risk | Trains a model on earlier visits, scores later ones, lists upcoming visits to call |
| Reminder A/B test | Compares no-show rates of two reminder texts with an interval and a split check |

## How the AI is kept honest

- **A proposed mapping does not load until it passes.** The server tests each field on each row and needs 98 percent to pass, for the model's proposal and for hand edits alike. A column that passes its test can still be the wrong column, so a person approves.
- **The model is sent masked samples.** Values shaped like a first and last name become `NAME` and record numbers become nines. Names written another way would need another mask.
- **The screen says who proposed.** The label names the model that answered. With no usable answer, rules that test column values make the proposal and the label says so.
- **The risk model is scored on visits after its training window.** It is shown beside a plain rule, the share of past visits missed, so you can see what the model adds. The data is generated, so the score says nothing about real patients.

![Mapping check: appointment time pointed at the wrong column fails and loading is disabled](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinic-appointment-warehouse/docs/mapping-check.png)

## Architecture

```mermaid
flowchart LR
  A[Four clinic exports] --> B[landed: all text]
  B --> C[stg: typed and coded]
  C --> D[checked: one reason per bad row]
  D --> E[ranked: newest copy wins]
  E --> F[fact_appointment, dim_patient, dim_provider]
  F --> G[SQL reports]
  F --> H[No-show model and A/B test]
  M[Mapping proposal] --> T[Row tests] --> B
```

## Stack

| Part | Choice |
|---|---|
| Pipeline and warehouse | SQL files run by DuckDB |
| Service | Python, FastAPI |
| Model | scikit-learn logistic regression |
| Mapping proposal | Language model through a gateway, with value rules as fallback |
| Page | One HTML file, no build step |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn clinicwh.api:app --port 8080
```

Open <http://localhost:8080>. To use a model, set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint.

## Technical details

- **Pipeline:** the SQL is in `src/clinicwh/sql`. It is extract, load, transform: exports land as text, then SQL types them, codes outcomes and reminders, applies the quality rules and builds the star schema.
- **Repeat loads:** the natural key is clinic, patient and appointment time. The copy from the newest file wins.
- **Privacy:** patient keys are HMAC-SHA256 of clinic and record number. Set `PATIENT_KEY_SECRET` outside a demo. The modelled tables carry birth year and no name column.
- **A/B test:** two-proportion z-test on completed visits, with a sample ratio check on patients. Visits from one patient are treated as independent, which makes the interval narrower than it should be.
- **State:** the warehouse is rebuilt in memory from the exports for your choices, so one visitor does not change another's numbers.
- **Data:** `src/clinicwh/synth.py` generates it with fixed seeds, including the faults and the effect of the two-way reminder.
- **Tests:** `tests/test_app.py` covers the reconciliation, the late file, masking, the mapping checks and the refusal to load.
- **Not included:** scheduled runs, a cloud warehouse, HL7 or FHIR parsing (one feed only borrows FHIR status codes), sign-in.
