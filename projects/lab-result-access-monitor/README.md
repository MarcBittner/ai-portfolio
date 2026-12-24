# Lab Result Access Monitor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lab-result-access-monitor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A diagnostics lab keeps tumor sequencing and germline results, and a compliance reviewer must
find who opened them without a reason. This app reads two weeks of access logs, groups the odd
record opens into a few ranked cases, explains each one and replays the log under tighter rules.

**Live demo: [lab-result-access-monitor.demo.tanglement.ai](https://lab-result-access-monitor.demo.tanglement.ai)**

The lab, its staff, patients and records are all invented.

![Record access counts and the ranked cases with their evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-result-access-monitor/docs/main.webp)

## Try it

1. Read the summary line: 553 record accesses become 5 cases. The top one is a bulk export by a billing worker.
2. Press **Explain with AI** on a case. When a model writes the answer, the page shows its tier and whether it passed the check. It can take a while.
3. Open **Looked odd, was fine**. It lists night reads after failed quality control, an emergency read and a shift cover, with the reason for each.
4. Under **Close it**, tick **Record opens need a case assignment or a written break-glass reason**, **Service tokens can only read the sections they declare** and the export limit box. The page shows 55 accesses refused and 0 legitimate ones blocked.

## What it does

| Part | What it does |
|---|---|
| Cases, worst first | Odd reads grouped into cases, with a score, the evidence, the log lines and a written next step |
| Explain with AI | Asks a model to reword one case. The model's wording is checked before it is shown |
| Looked odd, was fine | Reads that were allowed by an emergency note, an on-call page or a shift cover |
| Close it | Replays the same log with up to three controls switched on |
| Scorecard on the planted incidents | Compares the monitor with a rule that flags work outside 7am to 7pm |

## How the AI is kept honest

- **Rules decide what is flagged.** Weighted signals in plain code pick the cases and scores; the model only rewords. The limit: the weights and signals were written for this made-up log.
- **A reason counts, not the time of day.** An open is compared with dated assignments, claims, pickups, on-call pages and shift covers. The after-hours rule on the same log leaves 116 lines to read and catches 4 of 5 incidents. The limit: the reasons must be recorded.
- **The model's wording is checked.** It is not shown if it has digits missing from the evidence, contains no part of the staff name, uses a listed motive or clearing phrase, or runs past 600 characters. The limit: numbers written as words and other accusations pass, and a name part inside another word counts. A reply of the wrong shape leaves the request unfinished.
- **Controls are tried on the log first.** The replay counts the reads refused under the boxes you tick. The limit: "legitimate" means a read that no signal flagged, so the count cannot show a mistake the signals share.

![The same two weeks replayed with the controls switched on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-result-access-monitor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Seeded log in memory] --> M[Signal rules and cases]
  M --> A[FastAPI app]
  A --> B[One static page]
  A --> R[Replay under controls]
  A -. on request .-> G[Model gateway]
  G --> V[Text check] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, one static page |
| Server | Uvicorn |
| Data | Made-up records in memory, no database |
| AI | Optional chat endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and git.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/lab-result-access-monitor
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m pram.evaluate
uvicorn pram.api:app --port 8080
```

## Technical details

- **Signals:** a bulk export and a service account outside its scope are flagged even with an assignment.
- **Controls:** they exist only in the replay. Ticked alone, the export limit allows 15 patient records in an hour. The second approver its label mentions is not built.
- **Break-glass:** a reason that starts with `break-glass:` counts as cover, and its text is not judged. The export and service-account rules still apply.
- **Privacy:** no sign-in and no real data. When you press the explain button, the case title and evidence, with the invented names, go to the model endpoint. Without `LLM_GATEWAY_URL` the page shows the text written by code.
- **Data:** generated from a fixed seed: 9 staff and services, 86 patients and 14 days, with planted incidents and look-alikes that were in fact fine.
- **Tests:** the planted incidents are typed by hand. They guard against regressions on this data and say nothing about accuracy on real logs.
- **Not included:** streaming logs, learned baselines per user, connections to identity or lab systems, sign-in.
