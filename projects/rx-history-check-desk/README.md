# Prescription history check desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rx-history-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Before a pharmacist hands out an opioid or another controlled drug, someone has to look at what
the patient already takes. This app does that first pass: it lists waiting prescriptions with the
riskiest first, marks the fill records that its warnings use, and drafts a chart note.

**Live demo: [rx-history-check-demo.tanglement.dev](https://rx-history-check-demo.tanglement.dev)**

All patients, prescribers, pharmacies and records are invented.

![The queue of waiting prescriptions beside one patient's findings and fill history](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rx-history-check-desk/docs/main.webp)

## Try it

1. Press **Reset demo data**. The first patient in the queue is marked **High risk**, with five findings.
2. Press **Draft with a planted error**. Six sentences are marked **Supported**. A seventh, about fentanyl, is marked **Refused** with the reason.
3. Press **Release to dispense** with the reason box empty. You will see "Write a reason of at least 15 characters".
4. In the reason box type "Call the prescriber about the overlap", then press **Hold and call prescriber**.
5. Read the **Audit log**. It has your decision and the saved note, without the refused sentence.

## What it does

| Part | What it does |
|---|---|
| Queue | Waiting prescriptions first, ordered high risk, needs review, then no findings |
| Findings | Daily opioid dose, opioid with a sedative, early refill, several prescribers or pharmacies |
| Fill history | The patient's records, with those used by a finding marked |
| Chart note | A draft in which each sentence cites records and is checked against them |
| Decision | Hold or release, with a reason where needed, written to an audit log |

## How the AI is kept honest

- **Fixed rules decide the risk, not a model.** The same records on the same day give the same findings. The dose total counts only the opioids in its factor table.
- **A sentence is checked against the records it cites.** The check refuses a sentence with no citation, or with a listed drug name, a plain number or a year-month-day date that the cited records do not contain. It reads words and digits, not meaning: other date forms, numbers with commas, spelled-out numbers, plurals and unlisted drugs can pass. The server runs it again on saving.
- **The drafter is not given the patient's name or birth date.** It receives record ids, drug, dose, quantity, days, fill date, source and the findings. The screen shows what was sent.
- **The database refuses to edit or delete audit rows.** A trigger does this, so it holds if the application code is wrong. It does not stop a truncate, a schema owner, or the demo reset, which rebuilds the log too.

![A draft with one sentence refused because it names a drug missing from the records](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rx-history-check-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A --> R[Risk rules]
  A --> D[Note drafter]
  D -->|if a key is set| M[Claude]
  D --> V[Sentence check]
  A --> P[(PostgreSQL with audit trigger)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React, TypeScript, Vite |
| Server | Python, FastAPI, psycopg |
| Data | PostgreSQL |
| Model | Claude when `ANTHROPIC_API_KEY` is set, otherwise a built-in drafter |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or newer, Node, and an empty PostgreSQL database. The app drops and rebuilds its tables each time it starts, so do not point it at data you want to keep.

```bash
export DATABASE_URL=postgresql://localhost/rxdesk
cd web
npm ci
npm run build
npm test
cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m rxdesk
```

Then open http://localhost:8080.

## Technical details

- **Dose:** opioid strength is converted to morphine milligram equivalents (MME) with factors from the 2022 federal opioid guideline. The total is rounded to a whole number; 50 or more needs review and 90 or more is high.
- **Other rules:** only fills from the last 90 days are read. An early refill means more than a quarter of the latest unfinished supply of that drug remains. Three or more prescribers or pharmacies among those controlled fills needs review.
- **Decisions:** holding, or releasing a high risk prescription, needs a reason of at least 15 characters.
- **Model replies:** if the call fails or the reply cannot be read, the built-in drafter is used. Some odd reply shapes still end in an error.
- **Not included:** sign-in and user roles, hospital system interfaces, a real monitoring program, and drugs outside the demo data. This is not a clinical tool.
