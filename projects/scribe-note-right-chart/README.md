# Did every visit note reach the right chart?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://scribe-note-right-chart-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A clinic starts using an AI scribe that writes visit notes into its records system (the EHR).
The EHR says "accepted" even when a note lands on the wrong visit. This page lets the engineer
on site replay the clinic's first day, find the setting that misfiled the notes, and repair the charts.

**Live demo: [scribe-note-right-chart-demo.tanglement.dev](https://scribe-note-right-chart-demo.tanglement.dev)**

The clinic, people and notes are invented.

![The first day on hold: 20 of 28 notes accepted, 6 misfiled, and two causes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scribe-note-right-chart/docs/screenshot.png)

## Try it

1. Open the page. It says "HOLD": the EHR accepted 20 of 28 notes, and 6 of those are misfiled. Press **Use AIP-3, the person in the slot**. The physician assistant's notes find their visits. Misfiled notes fall from 6 to 4.
2. Press **Use SCH-2, or PV1-19 for walk-ins**. Therapy notes leave the first visit of their series. 1 misfiled note is left.
3. Press **File only if one visit fits**. The stamp turns to "GO": 24 notes file themselves and 4 wait for a person.
4. Press **Send the corrections**. The line is lost on purpose: message 4 gets no answer. Press **Carry on from message** 4. The EHR says it already had that message. Now 27 notes are on the right visit and 1 signed note waits for health records.
5. Under **Site setup**, set **Largest gap between slot and recording** to 30 minutes. It is "HOLD" again: the narrower gap hides the second visit that fits, so one note is misfiled.

## What it does

| Part | What it does |
|---|---|
| What caused it | Tries 16 setting changes one at a time and shows what each fixes and costs |
| Site setup | Five settings, and how many notes the clinic can file by hand |
| Every note, one by one | Where a note belongs, where it landed, the SQL and the HL7 message |
| Put day one right | Cancels and files notes again, and carries on after a lost connection |
| Tell the clinic | A message for the clinic lead and a setup sheet |
| Try your own day | Takes a pasted or chosen HL7 feed, recordings and visit list |

## Why it is built this way

- **"Accepted" is not "right".** Each note is compared with the clinic's own list of which note belongs to which visit. Limit: without that list the page says "Not checked" and gives no advice.
- **Doubt goes to a person.** With "File only if one visit fits", a note with two possible visits is held. Limit: if the true visit is missing from the feed or outside the time gap, one wrong visit can still be the only fit.
- **Facts before rules.** Which field holds the visit number is a fact, so it is settled first and judged by right notes minus misfiled ones. Limit: a pair of changes that only helps together is not found.
- **A repair can stop halfway.** The cancel goes before the new filing, and a message without an answer goes again under the same ID. Limit: check how a real EHR treats a repeated ID.
- **Signed notes are left alone.** The HL7 cancel message is meant for notes not yet released, so a signed one is listed for health records. Limit: the page trusts the `signed` column.

![The repair finished after a lost connection](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scribe-note-right-chart/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI: main.py]
  A --> E[engine.py: replay and advice]
  E --> H[hl7.py: read messages]
  E --> S[(SQLite in memory)]
  E --> X[ehr.py: stand-in EHR]
  A --> R[repair.py: cancel, file, carry on]
  R --> X
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Matching | SQL in SQLite, in memory for one request |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/scribe-note-right-chart
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest -q
uvicorn rightchart.main:app --port 8080
```

## Technical details

- **Privacy:** pasted files live in memory for one request. The browser tab keeps only the sample's progress.
- **Limits:** 3000 messages, 400 recordings, 2 MB together. A note lists the 20 nearest visits that fit. The first AIP segment of an appointment is used.
- **Data:** one invented clinic day in `sample.py`. The stand-in EHR files an account number on the account's first visit.
- **Tests:** hand-worked cases, and a line lost at each of the 18 repair messages.
- **Assumption:** someone at the clinic checks one day's notes by hand.
- **Left out:** sign-in, a live network link and note writing. No model is used, because the same day must give the same answer twice.
- **Main choice:** the server keeps no state. A shared database would mix visitors.
- **At ten times the size:** keep parsed visits in a server database and replay only what changed.
- **Legal duties:** real use holds patient data at the clinic and its vendor under HIPAA. A note in another patient's chart needs the privacy officer's review.
