# Overnight backup and batch desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://overnight-backup-batch-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

It is 1:40 in the morning. A finance database backup has failed, a month-end batch job
has stopped and reports are due at 4:30. This app is a practice desk for the person on
that shift: what to check, what is safe to rerun and when to wake someone.

**Live demo: [overnight-backup-batch-desk-demo.tanglement.dev](https://overnight-backup-batch-desk-demo.tanglement.dev)**

All servers, jobs, logs and past nights are invented. Nothing connects to Avamar, Control-M or Windows.

![The overnight queue beside the first incident](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/overnight-backup-batch-desk/docs/main.webp)

## Try it

1. On **Incidents**, `INC-1` is open. Press **Read the log with AI**. It names the failed writer, quotes the log line and gives the procedure.
2. On **Batch chain**, press the rerun button for GL_POST_LOAD. The desk refuses, because the drive is still full.
3. Back on **Incidents**, pick `INC-2` and press **Run this step** twice. Then rerun the job on **Batch chain**: the chain now ends at 04:20, with 10 minutes to spare.
4. Pick `INC-4`, press **Run this step**, choose **Payments application on call** and press **Escalate**. The note carries the evidence.
5. On **Shift report**, press **Draft the handoff note**. **Reset shift** starts over.

## Screens

| Screen | What it does |
|---|---|
| Incidents | P1 and P2 alerts with their log, procedure steps, restore points and escalation |
| Batch chain | Job states, what each waits on, and the forecast against the 04:30 deadline |
| Backups | Tonight's 42 backup jobs, failed ones first |
| Shift report | Handoff note, restart rate, a trend against seven past nights, open items and activity |
| Read a log | Paste a log excerpt and look for a cause and a procedure |

## How the AI is kept honest

- **A quoted line has to be in the log.** A model reading whose quote is not found there is not shown. Limit: a real line can still be paired with the wrong cause.
- **The model does not run steps.** It reads logs and drafts notes. Rerun and step rules are plain code. Limit: they cover the sample incidents.
- **New figures sink a draft.** A handoff note with digits that match nothing in the shift data is replaced by a template. Limit: numbers in words, or a right figure in the wrong sentence, pass.
- **It works without a model.** If the model cannot be reached, keyword rules and the template take over, and the page says which answered. Limit: the rules know few phrases.

![The batch chain refusing a rerun](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/overnight-backup-batch-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> R[Shift rules] --> D[(Invented night, in memory)]
  A --> M[Log reader and note drafter]
  M -->|optional| G[Shared model gateway]
  M --> K[Quote and number checks]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one HTML page with its own script |
| Data | Invented shift held in memory, one copy per visitor |
| AI | Chat completions through a shared model gateway, with keyword rules as the fallback |
| Tests | pytest: rerun rules, restore points, escalation, model checks and the API |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/overnight-backup-batch-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
LLM_GATEWAY_URL= .venv/bin/python -m nightdesk   # http://localhost:8080, no model
```

Leave out `LLM_GATEWAY_URL=` to use the shared gateway, or set it to another endpoint of the same shape.

## Technical details

- **Commands:** the PowerShell lines in the procedures are shown, not executed. Their results are written into the sample data.
- **Clock:** it moves only when a step or escalation is done. That makes the order of work matter: clear the other alerts first and the batch misses 04:30.
- **Privacy:** the browser sends a random visitor id. State lives in memory and past 200 shifts the least recently used is dropped. Pasted text goes to the model service, so paste no real data.
- **Limits on the model:** 30 calls per visitor and 600 a day; after that the rules and the template answer.
- **Not included:** real Avamar, Control-M, ticket or cloud connections, sign-in and storage across restarts.
