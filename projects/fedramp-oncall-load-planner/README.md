# Who gets woken: an on-call load planner for commercial and FedRAMP work

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fedramp-oncall-load-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)

A cloud operations manager has tired engineers, noisy alerts and a FedRAMP rotation that only cleared people may
staff. This app replays four weeks of pages to find which alert changes are safe, then builds the next on-call rota.

**Live demo: [fedramp-oncall-load-planner-demo.tanglement.dev](https://fedramp-oncall-load-planner-demo.tanglement.dev)**

All engineers, alerts, pages and incidents are invented.

![Nights woken, decisions for the week and each alert with its replay result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fedramp-oncall-load-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. FedRAMP on-call was woken 7 nights a week, and one rota slot in the week of 18 January has nobody cleared to take it.
2. Press **Mute the 5 noisiest alerts**. The replay shows 14 real pages that would never be sent, including incident INC-2226. Nothing may ship.
3. Press **Apply safe changes**. FedRAMP drops to 1.5 nights. One security alert still waits for a sign-off. Type a name in **Security sign-off by** and press **Record sign-off**: 149 pages become 39 and a Terraform file appears.
4. Under **Next rota**, pick **Engineer D** in **Clear one more engineer**, keep **18 Jan** and press **Rebuild rota**. The empty slot is filled.
5. Press **Write the Monday note** for a short update to send upward.

## What it does

| Part | What it does |
|---|---|
| Decide this week | Rota gaps, load over your limit, sign-offs, changes to ship and work to automate |
| Alert replay | Tries a change on each alert and counts lost, late and hidden real pages |
| Night by night | Who was woken on which night, and which nights a change spares |
| Next rota | Primary and secondary for both sides, up to 8 weeks |
| Hand-off | A Terraform map of the safe changes and a note |
| Your own data | Paste or upload a page log and a roster |

## Why it is built this way

- **A quieter alert must not be a blind one.** A change passes only if no real page is lost, none is later than its severity allows (sev1 5 minutes, sev2 15, sev3 next morning) and none is folded into a noise page or a lower severity one.
- **Some alerts have no safe setting.** The sample database alert is one. The app says to fix the cause and take planned work off the sprint.
- **Security signals need a named sign-off.** A change to a security alert inside FedRAMP counts only after a named sign-off.
- **"Nobody can take it" is a solver result.** The rota is an integer program solved by SciPy. Cleared status, leave and one slot per person are hard rules. An empty slot costs far more than an unfair one. If time runs out, the screen says the rota is not proven best.
- **The note cannot say more than the facts.** A model may word it. Code refuses a draft with a new number, date, alert or engineer, one that leaves out an uncovered week, or one that claims cover that is missing. The rule-based note is shown instead, and the screen says which you are reading.

![The next rota, with the slot that no cleared engineer can take](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fedramp-oncall-load-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|log, roster, choices| A[FastAPI]
  A --> P[Line checks]
  P --> R[Alert replay]
  P --> S[Rota solver, SciPy]
  R --> D[Decisions and Terraform]
  S --> D
  D --> B
  A -.optional.-> M[OpenAI-compatible model]
  M --> C[Draft check] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Rota | SciPy `milp` with NumPy |
| Screen | Plain HTML, CSS and JavaScript, no build step |
| Model | Any OpenAI-compatible endpoint, called with httpx |
| Tests | pytest and Ruff. The Terraform is parsed with python-hcl2 |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
ruff check src tests && pytest -q
uvicorn oncallplan.main:app --port 8080
```

Or `docker build -t oncall . && docker run -p 8080:8080 oncall`.

## Technical details

- **Privacy:** the server stores nothing. Each request carries the log, roster and choices, so visitors cannot see each other's data and a restart loses nothing on the server. There is no sign-in, so the sign-off name is recorded, not verified.
- **Model:** set `LLM_GATEWAY_URL`, and optionally `LLM_GATEWAY_KEY` and `LLM_MODEL`. The call gets the decision text, never the page log.
- **Limits:** 3,000 pages, 60 alerts, 30 people, 120 days of log, 8 rota weeks, 1 MB per request.
- **How the replay reads a log:** `open_min` is how long the alert stayed firing. A hold longer than that means the page is never sent. For a page that needed action, this is a careful reading: the fix may be what cleared it.
- **Data:** 149 pages over four weeks and 8 engineers, in `src/oncallplan/sample`.
- **Tests:** replay and rota cases worked out by hand, the guided path over HTTP, bad input, and the model down or wrong.
- **Not included:** paging tool connectors, time zone rules for daylight saving (the roster gives a fixed offset), and applying the Terraform. Four weeks of history cannot show a failure that has not happened yet, so review each change.
