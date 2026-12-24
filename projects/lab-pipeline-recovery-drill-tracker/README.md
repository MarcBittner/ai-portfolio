# Lab recovery drill tracker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lab-pipeline-recovery-drill-tracker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A clinical lab has to show that it can get its systems back after a failure, not just say so.
This app scores recovery drills against each service's time and data-loss targets, asks a second
person to sign, and keeps the results in a log that reveals later edits.

**Live demo: [lab-pipeline-recovery-drill-tracker.demo.tanglement.ai](https://lab-pipeline-recovery-drill-tracker.demo.tanglement.ai)**

All services, people and drills are invented.

![The service board and a failed drill with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-pipeline-recovery-drill-tracker/docs/main.webp)

## Try it

The log is shared by visitors. If a drill is already signed, press **Reset the demo** first.

1. The page opens on drill DR-042, which took 305 minutes to recover against a target of 240. Press **Draft it with AI**. The note under the buttons says who wrote the summary.
2. Press **Sign into the evidence log**. It is refused, because the **Reviewer** box starts with the name of the person who ran the drill.
3. Type another reviewer and press it again. It is refused until you fill in **Action owner** and pick a **Due date** after 1 December 2026, the demo's today.
4. Sign, then press **Try to edit history**. A copy of the log gets a shorter recovery time, and the chain check catches it.
5. Press **Show the audit report** to read the record as plain text.

## What it does

| Part | What it does |
|---|---|
| Which services can we actually recover? | Five lab services, each with its latest drill, targets and state |
| Drill detail | Four checks, with the evidence for each and the fixes for any that failed |
| Summary for the auditor | A summary written by code, or drafted by a model |
| Second-person sign-off | Adds the drill to the log, or refuses it |
| Evidence an auditor can read | The signed records, a tamper test, the report and a reset |
| Summaries the checks refuse | Four misleading summaries and why each is turned down |

## How the AI is kept honest

- **Code decides pass or fail.** Two times are compared with the service's targets, restored records with the expected count, and the checksum result must be a match. The limit: the drills are prepared records, and nothing is measured live.
- **A summary is compared with the drill before signing.** Code checks its numbers, result word, service name, stated comparisons and claims of verification. The limit: some false statements and some wrong numbers can pass.
- **A model draft that fails a check is replaced.** The page shows the refused draft and its problems, and puts the code's summary in the box. The limit: you can edit that box, and only the same checks apply at signing.
- **The reviewer's name must differ from the operator's.** Capital letters and outer spaces are ignored. The limit: there is no sign-in, and a different spacing of the same name is accepted.
- **A changed record that is not rehashed shows.** Each record stores a hash of its contents and the previous record's hash. The limit: whoever recomputes hashes can hide an edit, removing the newest record goes unnoticed, and reset clears the log.

![Misleading summaries and the reasons they are refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-pipeline-recovery-drill-tracker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Drill scoring]
  A --> N[Summary checks]
  N -.optional.-> G[Model gateway]
  A --> L[(Hash-chained log in memory)]
  N --> E
  L --> N
  L --> E
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with an inline script |
| Model | Optional, reached over HTTP through a gateway set by `LLM_GATEWAY_URL` |
| Log | A chain of hashes, held in memory |
| Tests | pytest, with a small fake gateway for the model path |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/lab-pipeline-recovery-drill-tracker
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn drill.api:app --port 8080
```

Open port 8080. Set `LLM_GATEWAY_URL` to turn on model drafts.

## Technical details

- **Targets:** each service has a recovery time and a data-loss window. A drill older than 90 days counts as overdue, unless it failed, which shows first.
- **Privacy:** there is no sign-in.
- **State:** the log is lost on restart. A real system would also keep the newest hash somewhere the writer cannot change.
- **Not included:** no monitoring feed and no restore runner. The app does not run a drill itself.
