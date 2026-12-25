# Patch servers without colliding with website releases

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://patch-window-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that looks after a government client's servers has to patch them on safe days, prove
that each security finding is gone and report each week. This app plans the dates, holds back
items without scan evidence and drafts the client note.

**Live demo: [patch-window-desk.demo.tanglement.ai](https://patch-window-desk.demo.tanglement.ai)**

All servers, findings and costs are invented.

![Patch windows, scan findings and summary tiles](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patch-window-desk/docs/main.webp)

## Try it

1. Press **Plan patch windows**. Dates appear for the servers with patches waiting.
2. Change the date for web-01 to a Saturday. The app refuses it and says why.
3. Press **Mark patched** on the first server, then **Import new scan**, then **Close** on POAM-001.
4. Press **Run smoke checks**, then **Release to next group**. It is held. Press **Rebuild package repository**, run the checks again and release.
5. Press **Draft weekly update**. The line under the note says who wrote it.

## What it does

| Part | What it does |
|---|---|
| Patch windows | Plans dates for five servers and takes changes you make |
| Findings | Lists scan findings with due dates, plans and a close button |
| Desktop image | Releases a desktop image to three groups after simulated checks |
| Costs | Shows month-to-date spend against budget by service |
| Weekly update | Drafts a note for the client from the desk's figures |
| Change record | Lists up to 8 recent actions on windows, findings and the image |

## How the AI is kept honest

- **The model only words the weekly note.** A draft is shown when each run of digits in it is found among the facts. The limit: a right number in the wrong place passes, so can a decimal made of such runs, and numbers spelled out are not checked.
- **A finding closes on scan evidence.** The app refuses to close one that the latest scan still reports. The limit: the scan is simulated from which servers you marked as patched.
- **A patch date is checked.** The page refuses today, past days, weekends, days next to a release and a day already planned for the pair partner. The limit: release dates are fixed samples, and a partner already patched no longer counts.
- **A desktop group waits for passing checks.** Release is refused until the checks have run and passed. The limit: the checks are simulated.

![A held desktop image with the failing check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patch-window-desk/docs/after.webp)

A draft is also dropped if findings are overdue and it says neither "overdue" nor "past", or if
AI spend is over budget and the letters "over" appear nowhere outside "overdue". When no
gateway is set, or it cannot be reached, a fixed template writes the note.

Due dates follow severity: 15 days for critical, 30 for high, 90 for medium and 180 for low,
counted from the day a finding was found.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Desk in memory]
  D --> R[Date and due rules]
  A --> W[Weekly note]
  W -->|optional| M[Model gateway]
  W --> C[Number check or template]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and uvicorn |
| Screen | HTML, CSS and JavaScript files |
| Model | A gateway with a chat completions interface |
| Alert | A template file for a scheduled alert function |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/patch-window-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn patchdesk.api:app --port 8080
```

Set LLM_GATEWAY_URL before the last command to use a model.

## Technical details

- **Privacy:** there are no accounts. Visitors share one desk, so another person can change or reset it.
- **Today:** the sample date is fixed at 1 March 2027.
- **Alert:** the infra folder holds a template for a weekday alert on overdue items, and the function is in the code. The app does not write the file that the function reads.
- **Configuration findings:** the scan here does not clear them, so they stay open. You can record a plan for each.
- **Model limits:** replies are asked to be at most 250 tokens.
- **Not included:** real servers, a real scanner, real desktops or a deployed cloud stack.
