# Database restore drill desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pitr-recovery-drill-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone deletes the wrong rows in a database. The team needs to know how far back it can
restore, how much is lost and how long it takes. This desk answers from a catalog of
backups and archived change logs, and writes the steps. It runs none of them.

**Live demo: [pitr-recovery-drill-desk.demo.tanglement.ai](https://pitr-recovery-drill-desk.demo.tanglement.ai)**

All catalogs and incidents are generated and fictional.

![A recovery plan with the chosen backup and runbook](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pitr-recovery-drill-desk/docs/main.webp)

## Try it

1. With the first incident selected, press **Plan the restore**. You see the backup chosen, the recovery point, the time estimate and the commands.
2. Press **Ask the model to write the note**. The page shows who wrote the note.
3. Choose **A hole in the WAL archive** and plan again. Recovery stops before the gap, and the lost minutes are stated.
4. Choose **Last night's backup failed** and plan again. The plan uses the day before and runs over the time objective.
5. Choose **Large database, slow restore**, plan, then press **Ask the model to propose settings**. Open the **Eval** tab afterwards.

## What it does

| Part | What it does |
|---|---|
| Incidents | Six prepared cases to pick from |
| Catalog | Base backups and the change log archive on a timeline |
| Recovery plan | Verdict, chosen backup, estimate and commands |
| Recovery objectives vs settings | Worst-case loss and restore time for backup settings |
| Eval | Scores the planner on generated catalogs |

## How the AI is kept honest

- **Code chooses the backup and checks the log chain.** It takes the usable backup that reaches furthest, newest on a tie. The limit: restore and replay speeds are fixed assumptions.
- **A model note must name the plan's backup and recovery minute.** Otherwise the rule-written text is shown. The limit: the rest is unchecked, and a note can say the recovery is done.
- **A model's proposed settings are recalculated.** A proposal that misses either objective is replaced by the rules' choice. The limit: one that passes but costs more is accepted, and an objective typed very small or zero is changed before the check.
- **Approving only records an entry.** No command is run. The limit: there is no sign-in.

![Settings that miss the objective and the proposed change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pitr-recovery-drill-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Backup and log catalog] --> P[Planner] --> R[Plan and commands]
  P --> N[Model note] --> K{Names backup and time?}
  K -- yes --> S[Shown]
  K -- no --> T[Rule text] --> S
  C --> O[Objective check] --> M[Proposed settings] --> O
  R --> A[Recorded approval]
```

## Stack

| Part | Used |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, Pydantic and Uvicorn |
| Page | One static HTML file |
| Data | Generated in memory |
| Subject | PostgreSQL restore commands for pgBackRest |
| Model | Optional, through a chat completions gateway |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
PYTHONPATH=src python -m pitrdesk.evaluate
pytest -q
PYTHONPATH=src uvicorn pitrdesk.api:app --port 8080
```

Open http://127.0.0.1:8080. Set `LLM_GATEWAY_URL` to turn on the model steps.

## Technical details

- **Catalog.** Seven daily base backups and a change log in 5 minute segments, then, for four of the six incidents, damaged: missing segments, a failed backup, a stopped archiver or a target too old.
- **Estimate.** Restore runs at 150 MB a second for each job, replay at 12 times real time, plus 10 minutes of checks.
- **Eval.** Each incident is built with eight seeds and compared with the answer recorded for its catalog.
- **Audit.** Approvals live in memory and are shared by all visitors.
- **Privacy.** With a gateway set, the plan facts or settings and your address are sent to it.
- **Limits.** No real backup tool or database is contacted.
