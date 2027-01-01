# Who must be told after a security alarm, and by when

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-log-breach-notice-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude Sonnet](https://img.shields.io/badge/Claude-Sonnet-D97757)

A firm that keeps health records for care agencies gets an alarm: an account downloaded client files at night.
This page works out from the logs whether it is a breach, whose records, and the last day to tell each party.
It is a work aid, not legal advice.

**Live demo: [cloud-log-breach-notice-desk-demo.tanglement.dev](https://cloud-log-breach-notice-desk-demo.tanglement.dev)**

All data is invented.

![The verdict and the notice dates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-log-breach-notice-desk/docs/screenshot.png)

## Try it

1. Press **Work out who must be told**. The page says **Treat as a breach: 612 clients of 3 agencies**, with a table of last days per agency. Under **What the account did**, press **Show query and rows** on any line.
2. Under **What turned out to be true?**, set **Did every download finish?** to **No: the cut-short ones cannot be opened**. Set **When did someone see the alarm?** to **Nine days later**. Press **Assess again**. The count falls to 552. The largest agency drops under 500: no media notice, and its health department report moves to March 1, 2027.
3. Under **Contain: replay the same night**, tick **End the account's sessions** and **Require the second factor**. Press **Replay the night**. You see which downloads still get through. Add **Replace the storage keys** and replay: the nightly backup stops too.
4. Press **Write the executive summary** or **Write the agency letter**. A line says who wrote it.

## What it does

| Part | What it does |
|---|---|
| Verdict and dates | Last day for each party, per agency |
| Timeline | Each finding with its SQL, its KQL (not run) and log rows |
| Changed facts | Encryption, good faith, unfinished downloads, late notice, four risk factors |
| Replay | Five containment steps and the honest work each one stops |
| What goes out | An executive summary and an agency letter |
| Reset sample data | Returns to the first view |

## How the AI is kept honest

- **Code decides, the model only words it.** Verdict, counts and dates come from `rules.py`.
- **A model draft is checked before you see it.** Every number, date and time must be in the findings, or the rules write the text. One of the four recorded drafts fails this check, and the page shows that. The limit: a right figure beside the wrong word still passes.
- **A letter gets only its own agency's figures.**
- **What the logs cannot tell is counted as reached.** Reads by a storage key or signed link from an unknown address are listed apart and included.
- **A person answers the four risk factors.** A breach is presumed until you answer all four and tick the box.
- **Every count is checked twice.** A test recounts the raw lines with a plain loop that shares no code with the queries.

![The log replay with containment steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-log-breach-notice-desk/docs/detail.png)

## Who runs it this way

- [NIST SP 800-61r3](https://nvlpubs.nist.gov/nistpubs/specialpublications/nist.sp.800-61r3.pdf): incident response as part of risk management.
- [45 CFR 164.402](https://www.law.cornell.edu/cfr/text/45/164.402): what a breach is, its exceptions, the four factors.
- [164.404](https://www.law.cornell.edu/cfr/text/45/164.404), [164.406](https://www.law.cornell.edu/cfr/text/45/164.406), [164.408](https://www.law.cornell.edu/cfr/text/45/164.408), [164.410](https://www.law.cornell.edu/cfr/text/45/164.410): who is told and by when. Media above 500 residents of a state, HHS at 500 or more.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> Q[actor.py: SQL queries] --> D[(SQLite, built at start)]
  A --> R[rules.py: breach and dates]
  A --> P[replay.py: containment]
  A --> F[drafts.py: write and check]
  F -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | SQLite in the container, tables named and shaped after Azure Monitor log tables |
| AI | Recorded Claude Sonnet drafts, or an OpenAI-compatible `LLM_GATEWAY_URL` |
| Tests | pytest, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11.

```bash
cd projects/cloud-log-breach-notice-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m breachdesk
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no typed text, nothing stored about visitors.
- **Limits:** a subset of the real columns. No real cloud account is read.
- **Data:** one fixed made-up tenant of two days, about 3,300 log lines, built from a fixed seed.
- **Tests:** rule edges (499, 500, 501, a weekend day 60, late notice), facts, steps, routes, draft check.
- **Assumptions:** a token lasts 75 minutes, a role change takes 10 minutes, steps act 20 minutes after the alarm. The alarm rule is invented. Discovery is the alarm's day.
- **Left out:** state laws, the law enforcement delay (164.412), notice methods and content (parts of 164.404), sending anything.
- **Main choice:** code decides and a model only writes. Not taken: a model reading the logs, whose counts cannot be checked line by line.
- **At ten times the size:** the queries move to the log workspace as KQL, and the file index becomes a table there.
- **Held data:** only invented data, in the container. With real records this is health data under HIPAA, and needs sign-in, access logging and a signed agreement with each agency.
- **Gateway:** receives invented figures only. `LLM_MODEL`, `LLM_API_KEY` optional.
