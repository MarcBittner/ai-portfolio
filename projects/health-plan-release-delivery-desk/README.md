# Delivery and release desk for a health plan agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://health-plan-release-delivery-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company sells health plans an agent that reminds members about refills, books screenings
and arranges rides. Its engineering lead has to know whether each plan will get what was
promised, and whether the next release is safe. This app answers both and drafts a note to
the plan.

**Live demo: [health-plan-release-delivery-desk.demo.tanglement.ai](https://health-plan-release-delivery-desk.demo.tanglement.ai)**

All plans, people, members and numbers are invented.

![Promises to health plans with owners, forecasts and delivery measures](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-plan-release-delivery-desk/docs/main.webp)

## Try it

1. On the first tab, find "Eligibility feed from the claims system" and choose Lee Chen as its owner. The "no owner" tag becomes a lateness figure.
2. On "Spanish language ride booking", press **Move 4 items later** twice. The forecast date moves earlier and the days late drop.
3. Open **2 Release gate**. It reads Blocked. Type a name in **Approver name** and press **Ship release**. It is refused with the number of failing cases.
4. Tick the four fixes one at a time and watch the failing count fall. Press **Trace** beside case E-05 to see what the build did with a medication question. Tick **Onboard a fourth health plan**, then press **Ship release** again.
5. Open **3 Client update**, pick a health plan and press **Draft update**. Read the draft beside the facts. It can take about a minute.

## Screens

| Screen | What it does |
|---|---|
| Delivery commitments | Each promise with owner, open items, due date and forecast, under four delivery measures |
| Release gate | Member cases run against the release, each plan's settings, and the ship decision |
| Client update | A short note for a plan's chief information officer, worded from computed facts |

## How the AI is kept honest

- **Code picks the member action.** A function in `agent.py` decides what happens to a member. The model is called only to word the client note. The limit: the member cases are invented, and passing them says nothing about other members.
- **Shipping reruns the cases on the server.** A failing case, or an approver name under three characters, refuses the release. The limit: the approver is a typed name with no sign-in, and each "fix" is a switch in the demo.
- **Expected results are written apart from the build.** `expected` states what each contract requires and `decide` is what the build does. The limit: they share the plan settings, the quiet hour test and the medication word list, so an error there would not show.
- **Drafts get a few checks.** A draft is swapped for the facts if it has a run of digits, or a date written like February 8, that is not in the facts, or one of a few listed words such as guarantee or compliant. The limit: a date written another way, other wording such as "compliance", or two true numbers on the wrong promise, can pass, so a person reads it.

![The release gate after the steps above](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-plan-release-delivery-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[Browser page] --> API[FastAPI app]
  API --> D[delivery.py: forecasts and measures]
  API --> A[agent.py: member cases and release decision]
  API --> L[llm.py: draft and checks]
  C[Plan settings] --> A
  L --> G[Optional language model]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with its own script |
| Forecast | Each squad's past weekly throughput, sampled at random |
| Model | A chat completions service at `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8080. Without `LLM_GATEWAY_URL` the client note shows the facts as written.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn plandesk.api:app --port 8080
```

## Technical details

- **Forecast:** for each promise the app replays 2,000 futures, sampling the squad's last eight weekly throughput figures, and reports the week by which 85 percent finish. A squad works its promises in due date order, so one delay pushes the next.
- **Delivery measures:** from a fixed list of 37 invented changes, weeks 7 to 12 against weeks 1 to 6.
- **Data:** six promises, three health plans and a fourth added by settings only, and 18 member cases.
- **State:** the server keeps none of your choices. They stay in the page and are lost on reload. A release is not recorded.
- **Privacy:** drafting a client note sends a fixed instruction, the computed facts and the caller's network address as the app sees it to the model service.
- **Not included:** sign-in, a real ticket or deploy feed, health record connections, sending messages, and compliance work.
