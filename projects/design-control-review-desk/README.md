# Design Control Review Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://design-control-review-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a medical software release is approved, someone in quality has to show that each
requirement is designed and tested, that risks are controlled, and that outside code, tools and
security issues are accounted for. This desk makes that pass over the records, lists what blocks
the release, and builds the evidence packet.

**Live demo: [design-control-review-desk-demo.tanglement.dev](https://design-control-review-desk-demo.tanglement.dev)**

The products, records and teams are invented. The result is not a regulatory decision.

![A release that is not ready, with its open findings and the clause behind each one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-control-review-desk/docs/main.webp)

## Try it

1. The page opens on **Variant calling pipeline 3.2**. It reads "Not ready for release", with 9 major findings and 1 minor. Each finding names a clause or a guidance document, and an action.
2. Find the one that starts with "VT-12", a test that ran on an older build, and press **Record fix**. The finding closes, the major count drops to 8, and the traceability matrix shows the test on the release build.
3. Press **Draft note to the team**. A short summary appears, with a line that says where it came from.
4. Press **Build audit evidence packet** for a text file view of the traceability table, the open findings and the list of outside software.
5. Press **Clinician report portal 2.1**, which has one usability finding, and then **Variant classifier patch 1.4.1**, which is ready for quality approval.

## What it does

- **Findings** lists open problems with area, reference, severity and the action that would close each one.
- **Traceability matrix** links each requirement to its risks, architecture items and tests.
- **Draft note to the team** sums up what blocks the release.
- **Build audit evidence packet** prints the traceability table, open findings and outside software as text.
- **Reset records** undoes the fixes you recorded.

## How the AI is kept honest

- **Rules decide, and a model only words the note.** The verdict and findings come from written checks before a model is called. Those checks cover parts of the named standards, so a clean result does not mean the whole standard is met.
- **A model note is checked before it is shown.** With major findings, saying ready or approved without the words "not ready" gets it rejected. The check looks at words, not meaning. In a trial, "You can ship this release today" passed, and so did a wrong count that used a number from elsewhere in the facts.
- **The note says where it came from.** The line under it reads model draft or rule-based template, with the reason if a draft was rejected. The label tells you the source, not that the note is right. An oddly shaped model reply can leave the page drafting, with no note.
- **It works without a model.** A template then writes the note from the findings. It is plainer, and names at most one place to start.

![The note to the team and its source, above the evidence packet](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-control-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|release and recorded fixes| A[FastAPI app]
  D[Sample release records] --> C[Copy of the records]
  A --> C --> R[Review rules]
  R --> F[Findings, matrix and verdict]
  F --> A
  F --> P[Evidence packet]
  F -->|facts| M[Language model] --> K[Draft check]
  K --> N[Note with its source]
  F --> N
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inside and no build step |
| Data | Python constants, with no database |
| AI | Optional chat endpoint, set by address |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn dcreview.api:app --port 8080
```

Then open http://localhost:8080. To let a model word the note, set `LLM_GATEWAY_URL` to an address that answers `/v1/chat/completions` without a key or a model name.

## Technical details

- **Checks:** `rules.py` refers to clauses of IEC 62304, ISO 14971, ISO 13485 and IEC 62366-1, and to the FDA premarket cybersecurity guidance. The code review check also rests on a site procedure.
- **Verdict:** one major finding makes a release "Not ready for release". Minor findings alone give "Ready with observations".
- **Record fix:** it assumes the work was done and asks for no proof. The finding then leaves the packet, with no mark that it was a demo fix.
- **Privacy:** recorded fixes live in the browser tab and are replayed on a copy of the records, so visitors do not change each other's view. There is no sign-in. With a model connected, it gets the release name, the verdict, the counts and up to six findings.
- **Tests:** the planted defects are found and no others, a fix closes only its own finding, and an overreaching draft is rejected. They do not call a model.
- **Not included:** uploading your own records, saved reviews and electronic signatures.
