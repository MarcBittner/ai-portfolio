# AI and automation change control desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-automation-change-control-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company has AI tools and automations waiting to go into daily use, and each needs sign-offs
first. This app shows which ones may be released, what the others still lack, what fits in the
next change window, and how the ones already live are doing.

**Live demo: [ai-automation-change-control-desk-demo.tanglement.ai](https://ai-automation-change-control-desk-demo.tanglement.ai)**

All solutions, teams and figures are invented.

![The list of solutions with their readiness](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-automation-change-control-desk/docs/main.webp)

## Try it

1. On **Solutions**, click the row **Clinical-document intake**. Its tests and evaluation score pass, but two reviews and the change ticket are still open.
2. Click the row **Policy question assistant**. Its approvals are in, but its evaluation score of 0.87 is under the 0.9 floor.
3. Open **Change window**. The proposed plan of two solutions can go ahead and shows the staff hours it frees and the support hours it needs.
4. Press **Delivery lead's ask: everything high-value**. The plan is now blocked: two solutions are not ready, and there are too many changes and support hours.
5. Press **Draft the note** and read the small line under it. Then open **In production**, where the expense classifier is flagged.

## Screens

| Screen | What it does |
|---|---|
| Solutions | Six solutions with their status; click one for what it still lacks |
| Change window | Tick what goes into the next window and see it checked against the limits, with a note for the change board |
| In production | Adoption, cycle time, error rate, uptime and evaluation score (where there is one) for three live solutions |

## How the AI is kept honest

- **Code decides what is ready.** A solution needs the approvals that apply to it, passing tests with at least 80% coverage, monitoring, a runbook and a rollback plan. AI solutions also need a score of at least 0.90 and a human oversight step. The model has no part in this. The approvals are stored data, not read from a real system.
- **A plan is held to two limits.** The window has 3 change-board slots, and support has 14 hours a week. A plan over either one, or with a solution that is not ready, shows as blocked. The app only reports this; it releases and records nothing.
- **A model draft is checked before it is shown.** A number such as 12 or 0.5 standing alone is compared with the plan's figures and limits, an id such as S2 with the list, and a blocked plan's draft needs a word such as blocked. This is a match, not a reading: "not blocked" passes, and so do numbers in words, digits right after a letter, and a right number in the wrong place.
- **The code's note stands in for a missing model.** If the gateway is not set, returns an HTTP error or says it has no model, or the draft fails a check, the note written by code is shown. A reply with no text in it is not always handled: it can leave a blank note or an error.

![A blocked plan with its reasons and the note to the change board](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-automation-change-control-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Solutions and control rules]
  A --> P[Change window plan]
  P --> N[Note written by code]
  N -->|on request| G[Model gateway]
  G --> K[Checks on numbers, ids and wording]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Python lists in memory, no database |
| AI | Optional, any gateway that answers `/v1/chat/completions` without a key |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later. Set `LLM_GATEWAY_URL` to get model drafts; without it the code writes the note.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/uvicorn change_desk.api:app --port 8000
```

## Technical details

- **Privacy:** there is no sign-in and nothing is saved. The gateway receives the note about the invented solutions with fixed instructions, and any `x-visitor-id` header the caller sent.
- **Totals:** hours freed, support hours and users are sums over the ticked solutions, including ones that are not ready. The note gives the reason for only the first solution that blocks a plan.
- **Flags on live solutions:** score under 0.90, uptime under 99.5%, or fewer than half of eligible users adopting it.
- **Settings:** `LLM_MODEL` names a model for the gateway, and `LLM_TIMEOUT` sets how long to wait, 90 seconds by default.
- **API:** `GET /health`, `/api/solutions`, `/api/live`, `/api/plan`, and `POST /api/plan` with `promote` as a list of ids.
- **Not included:** real approval, ticketing or monitoring systems, and sign-in.
