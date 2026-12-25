# Go-live desk for breast imaging AI

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mammography-ai-go-live-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![pydicom](https://img.shields.io/badge/pydicom-555555)](https://pydicom.github.io/)

A team that installs breast imaging AI at hospitals and clinics has to know which sites can go
live, what blocks the others, and who has time to fix it. This desk runs the checks for each site,
reads the error log, and shows each engineer's week.

**Live demo: [mammography-ai-go-live-desk-demo.tanglement.dev](https://mammography-ai-go-live-desk-demo.tanglement.dev)**

All sites, people and data are invented.

![Site list with go or no-go verdicts and the team's hours](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mammography-ai-go-live-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The top line shows 8 implementations in progress, 6 blocked, 2 cleared and 1 engineer over capacity. Visitors share this data, so reset before you start.
2. Press Lakeside Breast Center. Under **Go-live checks**, two rows read "Fail": the order does not match the images, and the send node calls the wrong name.
3. Press **Diagnose log**. You see the two causes, the log line each came from, and the next step.
4. Press **Apply fix and rerun** on one failing row, then on the other. The site changes to "Go".
5. Press Harbor Imaging Group, choose Priya under **Assigned engineer**, then press **Draft customer update**. No engineer is over capacity now, and you get a note that names the open item. Nothing is sent to the site.

## What it does

The app is one page with these parts.

| Part | What it does |
|---|---|
| Totals and site list | Each site's delivery model, stage, go-live date, engineer, verdict and open checks |
| Site checks | Pass or fail for each check, what is wrong, the playbook step and a simulated fix |
| Gateway log | An editable log and the causes found in it |
| Test order received | The site's HL7 order message |
| Cloud move | For an on-premise site, what still blocks a move to cloud |
| Customer update | A draft note to the site's IT contact, with who wrote it |
| Team this week | Hours committed against each engineer's capacity |
| Recurring problems | Which failing checks hit which sites, with the playbook step |

## Why it is built this way

- **The verdict comes from the checks.** A site shows "Go" when each of its checks passes; there is no field to type it in. The limit: it is only as good as the checks, and the fixes here are simulated.
- **Image and order checks parse the messages.** Views, image type and transfer syntax are read from DICOM header objects, and the order match from an HL7 message. These objects are built by the app, with no pixel data, and the certificate check is a simulated flag.
- **The log is read by fixed rules that quote line numbers.** An engineer can check each finding against the log. A failure that matches no rule is not reported.
- **A model may write the customer note, and code checks it.** With items open, a draft is replaced by the standard template if it leaves out a title or contains a listed phrase such as "is ready" as written. Other wordings can get through. The screen says who wrote the note.

![A site's checks with the failing rows and playbook steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mammography-ai-go-live-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> S[(Sites in memory)]
  S --> M[DICOM headers and HL7 order]
  M --> C[Checks]
  C --> V[Verdict, team and recurring problems]
  S --> L[Gateway log] --> R[Signature rules]
  C --> D[Draft note]
  D -.->|optional| G[Chat completions endpoint]
  G --> K{Code check}
  K -->|fail| T[Standard template]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Imaging data | pydicom for header objects, a small HL7 v2 builder and parser |
| Page | Plain HTML and CSS with one script file |
| State | In memory |
| Model | A chat completions endpoint, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
export LLM_GATEWAY_URL=...   # optional, a server with /v1/chat/completions
python -m golive             # http://localhost:8080, API docs at /docs
```

## Technical details

- **Checks:** four screening views, image type, transfer syntax, accession and patient ID match, the name the send node calls, and the certificate. Cloud sites also get a peak uplink check, and EU cloud sites a data region check.
- **Uplink need:** studies per day at 160 MB each, over 8 open hours, times a peak factor of 3.
- **Data:** nine invented sites and five engineers. Go-live dates are counted from the day the data is built, at start or reset.
- **State:** it resets on restart and on **Reset sample data**, and all visitors share it. There is no sign-in.
- **Privacy:** with a model configured, the site name, go-live date and open item titles are sent to it, with the client address the server sees as a header. A pasted log is not sent.
- **Limits:** there is no live DICOM network connection, storage or real PACS or interface engine link. A model reply in an unexpected shape can fail the draft request.
