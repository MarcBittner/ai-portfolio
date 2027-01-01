# Who could join this study, and which record line says so

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://study-entry-rule-line-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude: recorded answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A research study only takes people who meet its entry rules. Finding them means reading years of records,
where values go stale and notes are vague. This app checks 60 records against 8 rules and shows the dated
line behind each answer. When the record cannot settle a rule, a nurse is asked.

**Live demo: [study-entry-rule-line-finder-demo.tanglement.dev](https://study-entry-rule-line-finder-demo.tanglement.dev)**

The study and every patient are made up. This is not medical advice.

![The three lists and the score after checking 60 records](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/study-entry-rule-line-finder/docs/screenshot.png)

## Try it

1. Press **Check 60 records**. You see 16 **Fits**, 20 **Does not fit** and 24 **Nurse must look**, and the score against the hand labels.
2. Press **Open patient 44**. The medicine rule reads **Ask**: a note says "Stopped the semaglutide over the summer", and the six month line falls inside that summer.
3. Press **Save that answer**. The nurse answer "stopped 15 Jun 2026" becomes a new record line, and patient 44 moves to **Fits**.
4. Press **Change 90 to 180 days**. Patient 39 moves to **Fits**, shown with the blood test of 5 Oct 2026 that moved them.
5. Press **Close the tour**, then **Reset sample data**.

## What it does

| Part | What it does |
|---|---|
| Three lists | Fits, does not fit, nurse must look |
| One patient | Each rule as met, not met or ask, with the dated record lines |
| Nurse question | Your answer becomes a dated line and the rules run again |
| Apply and see who moves | Change any number. Everyone who moved is listed with the reason |
| Score | Right, wrongly let in, wrongly turned away, sent to a nurse |

## How the AI is kept honest

- **The model copies, code decides.** A Claude model reads each free note once and returns facts with the quoted words. It gives no verdict. Code turns "over the summer" into a first and last day.
- **A quote must be in the note.** If the quoted words or the time words are not there, the fact becomes "unsure" and goes to a nurse. The limit: a fact the model leaves out is not caught.
- **A missing line is never a no.** No entry about a medicine or a heart attack means "ask". A "never" or "none" older than a year also means "ask".
- **A number told in a note is not a lab result.** If it is newer than the result and would change the answer, a nurse looks.
- **Wrongly let in is counted first.** It is the worst mistake, and a test fails if any of the 60 labelled records is wrongly let in.

The page shows recorded answers, made while building with the prompt in `src/linefinder/data/note_prompt.txt`. With `LLM_GATEWAY_URL` set, a live model reads the notes instead. If that call fails, the page says so and uses the recorded answers.

![One patient with the note that leaves a rule open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/study-entry-rule-line-finder/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[One page] -->|rule numbers and answers| A[FastAPI]
  A --> R[rules.py decides]
  R --> D[(made-up records as JSON)]
  R --> N[reader.py checks note facts]
  N --> J[(recorded answers)]
  N -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | JSON files, no database |
| AI | Recorded Claude answers, optional OpenAI-compatible gateway |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Who runs it this way

- Studies publish entry rules as inclusion and exclusion lists. The pattern here is [this ClinicalTrials.gov record](https://clinicaltrials.gov/study/NCT07361640) (read through its [public API](https://clinicaltrials.gov/api/v2/studies/NCT07361640)). The rules in this app are made up.
- Record lines follow the idea of the HL7 FHIR [Observation](https://www.hl7.org/fhir/observation.html) and [MedicationStatement](https://www.hl7.org/fhir/medicationstatement.html) pages. It is a simplified form, not a FHIR server.
- Unit factors: [NGSP](https://ngsp.org/ifcc.asp) for HbA1c, [UnitsLab](https://unitslab.com/node/60) for LDL cholesterol.

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/study-entry-rule-line-finder
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m linefinder
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** nothing is stored. Rule changes and answers stay in your browser and are sent with each check.
- **Limits:** one made-up study. Rules are code, so a new kind of rule needs a developer.
- **Data:** made by `tools/make_records.py`; note answers by `tools/read_notes.py`.
- **Tests:** day 90 and 91, units, vague dates, silence, conflicts, nurse answers, the quote check, model failure.
- **The score:** one author wrote the records, the labels and the rules, with labels committed before the matching code. A full match shows the code does what was meant, not how it would do on real records.
- **Assumptions:** screening day is fixed at 4 January 2027. A "no" counts for one year. A nurse answer settles its rule.
- **Left out:** sign-in, uploads, medical code sets.
- **Main choice:** the model only extracts facts. Letting it judge each rule was not taken, because a verdict cannot be traced to a line.
- **At ten times the size:** notes would be read once when they arrive and stored, and matching would run in a database.
- **Legal:** real records would be protected health information. In the US, [45 CFR 164.512(i)](https://www.law.cornell.edu/cfr/text/45/164.512) sets when research may use them without a patient's signature. This demo holds none.
