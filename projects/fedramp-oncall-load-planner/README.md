# Who gets woken: an on-call planner for commercial and FedRAMP work

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fedramp-oncall-load-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)

A cloud operations manager has tired engineers, noisy alerts and a FedRAMP rotation that only cleared people may
staff. This app replays four weeks of pages to find which alert changes are safe, then builds the next on-call schedule.

**Live demo: [fedramp-oncall-load-planner-demo.tanglement.dev](https://fedramp-oncall-load-planner-demo.tanglement.dev)**

All engineers, alerts, pages and incidents are invented.

![Nights woken per week, the buttons to start with and the decisions for the week](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fedramp-oncall-load-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. FedRAMP on-call is woken 7 nights a week, and one slot in the week of January 18 is empty.
2. Press **Mute the 5 noisiest alerts**. The replay shows 14 real pages that would never be sent, and nobody paged for INC-2226. Nothing is ready to ship.
3. Press **Apply safe changes**. FedRAMP drops to 1.5 nights. One security alert waits for a sign-off. Type a name in **Security sign-off by** and press **Record sign-off**: 149 pages become 39.
4. Under **Next on-call schedule**, pick **Engineer D** in **Clear one more engineer**, keep Jan 18 and press **Rebuild schedule**. The empty slot is filled.
5. Under **Hand-off**, press **Download alarm_routing.tf** for the Terraform and **Write the Monday note**.

## What it does

| Part | What it does |
|---|---|
| Decide this week | Schedule gaps, load over your limit, sign-offs, changes to ship |
| Each alert, replayed | Tries a change on an alert and counts lost, late and hidden real pages |
| Night by night | Who was woken on which night, and which nights the changes spare |
| Next on-call schedule | Primary and secondary for both sides, up to 8 weeks |
| Hand-off | A Terraform map of the safe changes, and a note |
| Your own page log and roster | Paste or upload both as CSV |

## Why it is built this way

- **A quieter alert must not be a blind one.** A real page is one that needed action or was an incident. A change passes only if no real page in the log is lost, late for its severity, or hidden behind an earlier page that was noise, less severe or already over. The log cannot show failures that have not happened yet.
- **Some alerts have no safe setting.** For the sample database alert, none of the 39 settings tried is both safe and quieter. The app says to fix the cause.
- **A sign-off covers one change.** A change to a security alert inside FedRAMP waits for a named sign-off. A different change to that alert needs a new one. There is no sign-in, so the name is recorded, not verified.
- **"Nobody can take it" is a solver result.** The schedule is an integer program. Cleared status, leave and one slot per person are hard rules. If time runs out, the screen says the schedule is not proven best.
- **The note is checked against the facts.** Code refuses a model draft with a new number or date, an alert or engineer the facts do not name, or a missing gap week. It does not judge the meaning of a sentence. If a draft is refused or no model answers, the screen shows a rule-based note and says so.

![Each alert, night and slot after the guided path](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fedramp-oncall-load-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|log, roster, choices| A[FastAPI]
  A --> P[Line checks]
  P --> R[Alert replay]
  P --> S[Schedule solver, SciPy]
  R --> D[Decisions and .tf file]
  S --> D
  D --> B
  D -.optional.-> M[Language model]
  M --> C[Draft check] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Schedule | SciPy `milp` with NumPy |
| Screen | Plain HTML, CSS and JavaScript, no build step |
| Model | A chat completions endpoint, called with httpx |
| Tests | pytest and Ruff. The .tf output is parsed with python-hcl2 |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
python -m ruff check src tests && pytest -q
uvicorn oncallplan.main:app --port 8080
```

Or `docker build -t oncall . && docker run -p 8080:8080 oncall`.

## Technical details

- **Privacy:** the server does not store the log or roster. Each request carries them, so visitors do not share data. A reload brings the sample back.
- **Model:** set `LLM_GATEWAY_URL` to an endpoint in the OpenAI format, and optionally `LLM_GATEWAY_KEY` and `LLM_MODEL`. The call gets the decision text, not the page log.
- **Limits:** 3,000 pages, 60 alerts, 30 people, 120 days of log, 8 schedule weeks, 1 MB per request.
- **Late:** a hold over 5 minutes for sev1 or 15 for sev2. A sev3 page may wait for the next business morning.
- **How the replay reads a log:** `open_min` is how long the alert kept firing. If a hold is at least that long, the page is not sent.
- **Data:** 149 pages over four weeks and 8 engineers, in `src/oncallplan/sample`.
- **Tests:** hand-worked replay and schedule cases, the guided path over HTTP, bad input, and a model that is down or wrong.
- **Not included:** links to paging tools, daylight saving (the roster gives a fixed offset), and applying the Terraform.
