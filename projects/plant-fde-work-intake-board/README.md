# Plant work intake board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://plant-fde-work-intake-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Factory teams report more problems than a few engineers can fix. This app reads each report, scores
the ones it can, suggests an engineer where one fits, and checks whether shipped fixes paid off.

**Live demo: [plant-fde-work-intake-board.demo.tanglement.ai](https://plant-fde-work-intake-board.demo.tanglement.ai)**

All plants, engineers, reports and results are invented.

![Eight plant reports, most ranked with scores and engineers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plant-fde-work-intake-board/docs/main.webp)

## Try it

1. Press **Triage 8 reports**. Six are ranked, each with a priority, weeks of effort and an engineer or the mark "unstaffed". Two are listed below as not ranked.
2. Open **why this score** on a ranked row. You see impact, feasibility, strategic fit and the checks listed before go-live.
3. Read the engineer column. "travels" means the engineer is based at another plant. The two rows below say "split first" and "not digital".
4. Press **Read it**. The box already holds a report. The page says whether a model or the rules read it, then scores it if it can.
5. Press **Check shipped solutions**: one fix reads "on track", one "too early" and one "missed". **Show evaluation** scores the rule reader on 20 labelled reports.

## What it does

| Part | What it does |
|---|---|
| Intake queue | Reads the eight sample reports with rules, then ranks those it can score and suggests engineers |
| Your own report | Reads a report of 10 to 400 characters, with a model or with rules |
| Shipped fixes | Compares three shipped fixes with the gain that was predicted |
| Evaluation | Runs the rule reader over labelled reports, with a pass or fail gate |

## How the AI is kept honest

- **The model reads fields and code does the scoring.** It proposes the loss type, hours per week, systems, whether the data is digital and the scope. Code computes priority and effort from them, then picks an engineer using the plant and free weeks. The digital-data field is converted loosely, so the text "false" counts as true.
- **Some replies are thrown out whole.** An extra key, an unknown loss name, hours outside 0 to 200 or a system not on the list means the rules answer instead, and the page says so. A reply may leave fields out and gets unknowns or defaults for them. A reply in an unexpected shape can fail the request.
- **Some reports are set aside, not ranked.** With the rule reader, a whole-plant phrase in a report of over three words means split it first. Otherwise no loss word means not a digital problem. These are fixed word lists, so other wording slips through.
- **A shipped fix waits four weeks for a verdict.** Then the average of the last three weeks is graded by the share of the predicted gain that arrived: on track from about 80%, partial from half, otherwise missed. The results shown are typed into the sample data.

![A new report read by a model, with its fields and score](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plant-fde-work-intake-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Rule reader]
  A -. optional .-> M[Model server]
  M --> V[Field check]
  R --> S[Scorer and allocator]
  V --> S
  A --> D[Sample data in code]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional server with a `/v1/chat/completions` route, set by `LLM_GATEWAY_URL` |
| Data | Python lists in the code, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. It works without a model: the rules read the reports.

```bash
cd projects/plant-fde-work-intake-board
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn fdeboard.api:app --port 8000
```

To use a model, set `LLM_GATEWAY_URL` before starting. The request carries no key and no model name, so the server must accept that.

## Technical details

- **Privacy:** the app does not store the reports you type. With a model set and its box ticked, the report text and the visitor's address (from `x-forwarded-for` or the connection) are sent to that server.
- **Score:** 50% impact (hours a week, capped at 15), 30% feasibility and 20% fit.
- **Effort:** one week, plus one and a half if the data is not digital, plus half a week per system listed, from a fixed set of names.
- **Allocation:** highest priority first. An engineer needs the skill and enough free weeks, and one at the same plant is preferred.
- **Go-live checks:** they are listed, not enforced. A change-control sign-off is added for MES, ERP, PLC, SCADA and CMMS, not for CNC or other controllers.
- **Scrap reports:** "scrap about 40 brackets a month" is turned into hours at a quarter hour per part, an assumption. The pattern needs plain digits and one word before "a month".
- **Model flag:** "agrees with rules" compares the loss type only.
- **Your own report** is staffed as if all engineers were free; it ignores the eight sample reports.
- **Limits:** the evaluation cases were written for the same rules, and the app has no login or rate limit.
