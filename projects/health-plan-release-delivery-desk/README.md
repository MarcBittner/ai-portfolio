# Health plan release and delivery desk

[![live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://health-plan-release-delivery-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![license](https://img.shields.io/badge/license-proprietary-lightgrey)](LICENSE)
![Python 3.11](https://img.shields.io/badge/python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![model](https://img.shields.io/badge/model-LLM%20gateway-6f42c1)

A company sells health plans an agent that reminds members about refills, books screenings and arranges rides. Its engineering leader has two questions each week: will every plan get what it was promised, and is the next release safe to send to members. This app answers both, and drafts the note to the plan.

Live: **https://health-plan-release-delivery-desk-demo.tanglement.dev**

All plans, people, members and numbers are invented.

![Delivery commitments to health plans with owners, forecasts and delivery measures](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-plan-release-delivery-desk/docs/board.png)

## Try it

1. On **1 Delivery commitments**, read the status column. Under Accountable owner for "Eligibility feed from the claims system", choose **Lee Chen**. The "no owner" tag is replaced by its forecast status.
2. On "Spanish language ride booking", press **Move 4 items later** twice. The forecast date moves earlier and the days late drop.
3. Open **2 Release gate**. It reads Blocked. Type a name in **Approver name** and press **Ship release**: the release is refused with the number of failing cases.
4. Tick the four fixes one at a time and watch the failing count fall. Press **Trace** on E-05 to see what the build did with a medication question. Tick **Onboard a fourth health plan**, then press **Ship release** again.
5. Open **3 Client update**, pick a health plan and press **Draft update**. Read the draft beside the facts it was allowed to use. This can take half a minute.

## Screens

| Screen | What it does |
|---|---|
| Delivery commitments | Promises to each plan with owner, open items, due date and forecast, above releases per week, lead time, failed changes and time to restore |
| Release gate | Runs the member cases against the release candidate, lists each plan's configuration, and takes the ship decision |
| Client update | Words a short update for a plan's chief information officer from computed facts |

## How the AI is kept honest

- **Code picks the member action.** The agent's decision is a function in `agent.py`. The model words the client update and does not choose who is contacted. This holds only for this app's one model call.
- **The ship button reruns the cases on the server.** A failing case or a missing approver returns a refusal. The approver is a typed name, not a signed-in identity.
- **Expected results are written apart from the build.** `expected()` states what each contract requires and `decide()` is what the build does. They share the quiet hour and medication word tests, so a mistake there would not show.
- **Drafts are checked against the facts.** A number or a named date that is not in the facts, or words like "guarantee" or "compliant", swaps the draft for the facts. It does not catch two true numbers attached to the wrong promise, so a person reads it.
- **Retrieval is shown in the trace.** Each case lists the policy passages ranked for it by shared words. The passages explain the case; the decision reads the configuration.

![Release gate blocking a candidate build, with each plan's configuration](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-plan-release-delivery-desk/docs/gate.png)

## Architecture

```mermaid
flowchart LR
  UI[Browser page] --> API[FastAPI]
  API --> D[delivery.py forecasts and measures]
  API --> A[agent.py cases and release decision]
  API --> L[llm.py draft and checks]
  C[Plan configurations] --> A
  L --> G[LLM gateway]
```

## Stack

| Part | Choice |
|---|---|
| API | Python 3.11, FastAPI, Pydantic |
| Page | One HTML file with plain JavaScript |
| Forecast | Seeded resampling of each squad's weekly throughput |
| Model | An OpenAI-style gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` the update tab shows the facts as written.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn plandesk.api:app --port 8080
```

## Technical details

**Privacy.** No member records are used. The update tab sends only the computed facts to the model gateway.

**State.** The server keeps none. Your owner choices, moved items and fixes stay in the page and are lost on reload. A release is not recorded anywhere.

**Forecast.** For each squad the app replays 2,000 futures by sampling its last eight weekly throughput figures, and reports the week by which 85 percent finish. A squad works its promises in due date order, so one delay pushes the next.

**Delivery measures.** Computed from a fixed list of 37 invented changes, comparing weeks 1 to 6 with weeks 7 to 12.

**Data.** Six promises, three health plans plus one that is added by configuration, and 18 member cases.

**Not included.** Sign-in, a real ticket or deploy feed, FHIR or EDI connections, sending messages, and any HIPAA or SOC 2 control work.
