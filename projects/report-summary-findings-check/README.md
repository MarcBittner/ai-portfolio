# Does a scan report's summary match its findings?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://report-summary-findings-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
![Claude Sonnet](https://img.shields.io/badge/Claude-Sonnet-D97757)

A radiologist writes what they saw on an X-ray or scan (the findings), then a short summary that the next doctor acts on.
A wrong side or size in that summary can mislead. This app puts each summary sentence beside the finding it rests on, and stops the signature on a mismatch.

**Live demo: [report-summary-findings-check.demo.tanglement.ai](https://report-summary-findings-check.demo.tanglement.ai)**

Every report is made up. No pictures, no diagnosis, no medical advice.

![A summary sentence beside its finding, stopped because the side differs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/report-summary-findings-check/docs/screenshot.png)

## Try it

1. Leave **Report** on "Chest X-ray, cough and fever" and press **Check this summary**. The page says "Stopped: 1 remark is open." The summary says left, the findings say right.
2. Press **Accept the fix**, then **Sign report**. The sentence becomes "Small right pleural effusion.", the log records the old and new wording, and the report is signed.
3. Beside "No pneumothorax." press **Edit**, change the full stop to "!", and press **Check again**. The page says "Opened again: the wording changed after it was signed."
4. Choose "CT of the lung arteries, sudden breathlessness" and press **Check this summary**. A blood clot in the findings is missing from the summary.

## What it does

| Part | What it does |
|---|---|
| Report and Check this summary | Eight made-up reports. Findings and summary are shown before the check |
| Sentence boxes | Each summary sentence beside the findings it rests on, with any mismatch |
| Accept and Refuse | Accept changes the wording where code can write a fix; Refuse keeps it. Both are logged |
| Edit | Changes one sentence and checks the report again |
| Sign report | Works only when no remark is open; shows the reason when it cannot |
| Show as FHIR R4 | The report as received and as it stands, and a Provenance record once signed (FHIR is a standard for exchanging health data) |
| Reset sample data | Brings back the first visit |

## How the AI is kept honest

- **The model reads, code compares.** A Claude Sonnet model turned each sentence into finding, organ, side, size, certainty and quoted words. These answers were recorded once with a saved prompt. `check.py` does all the comparing.
- **A reading must be backed by the sentence.** The quote must appear word for word, a side must be named, and each size must stand there. A live answer that fails this is dropped and plain rules read the sentence.
- **The page says who read what.** The wording each offered fix writes is recorded too. A sentence you type has no recorded answer: it goes to the model at `LLM_GATEWAY_URL` if set and quick enough (4 s), otherwise to plain rules, and is tagged.
- **What cannot be compared is not passed.** A sentence where nothing was read, or a size that was lost, raises its own remark.
- **Faults and false alarms are both counted.** On 80 made-up reports, 40 with one planted fault and 40 without, the recorded readings catch 40 of 40 with 0 false alarms. Plain rules alone catch 40 of 40 with 4 false alarms. The labels were committed before the checking code. One author wrote the reports and the rules, so real reports will do worse.

![The log and the reopened report after a one-character change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/report-summary-findings-check/docs/detail.png)

## Who runs it this way

No product is copied. The design rests on two parts of a standard and one study.

- [FHIR R4 DiagnosticReport](https://www.hl7.org/fhir/R4/diagnosticreport.html) requires a status and a code, and has a `conclusion` field for the summary.
- [FHIR R4 Provenance](https://www.hl7.org/fhir/R4/provenance.html) records the target, the time and who acted, and can point to an earlier version.
- [A 2019 study](https://pmc.ncbi.nlm.nih.gov/articles/PMC6646440/) extracts findings with details such as location and size from radiology reports by machine learning. Here a side is its own field.

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> R[read.py: recorded, live or rules]
  R -. changed sentences .-> M[Model gateway]
  A --> C[check.py: compare]
  A --> F[fhir.py: DiagnosticReport, Provenance]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | Text files in the image; visitor changes in memory |
| AI | Recorded Claude Sonnet readings; optional OpenAI-compatible gateway |
| Tests | pytest, Vitest, ruff |
| Container | Docker, `python:3.11-slim`, with the built page committed |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/report-summary-findings-check
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
(cd web && npm ci && npm run build && npm test)
export LLM_GATEWAY_URL=...   # optional, with LLM_MODEL and LLM_API_KEY
python -m summarycheck       # http://localhost:8080
```

## Technical details

- **Privacy:** a cookie keeps each visitor's changes apart. They stay in memory and are gone on reset or restart.
- **Limits:** 300 characters a sentence, 12 sentences a part, 500 visitors held, 500 live model calls a day.
- **FHIR check:** `fhir.py` checks required fields only. It is our own check, not a FHIR validator. `POST /api/fhir/check` takes a DiagnosticReport, reads it with plain rules and keeps nothing.
- **Urgent list:** the findings that must reach the summary are a short list in `check.py`, made for this demo and not a clinical standard.
- **Weak point:** plain rules know only common short and misspelt forms of "left" and "right"; any other is compared without a side.
- **Assumption:** findings are right and the summary is what is checked.
- **Left out:** pictures, upload, confidence scores and chat; none of them helps decide whether two sentences agree.
- **Main choice:** the model reads and code judges, not a model asked "do these agree?", because each remark then names its words and can be tested.
- **At ten times the size:** a database for signatures and the log, a medical vocabulary in place of the short lists, and an evaluation on reports written by others.
- **Real use:** reports are health data, which [GDPR Article 9](https://gdpr-info.eu/art-9-gdpr/) treats as a special category. It would need sign-in, encrypted storage and an agreed place to hold it.
