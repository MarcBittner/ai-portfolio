# Release change options desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-change-options-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A delivery lead is building a new product for a client when something changes: a test system
arrives late, or the client asks for more. This desk shows which release dates move, what that
does to cost and margin, and which option to take to the client.

**Live demo: [release-change-options-desk-demo.tanglement.dev](https://release-change-options-desk-demo.tanglement.dev)**

The client, the plan and all figures are invented.

![Release plan with two late releases and three options](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-change-options-desk/docs/main.webp)

## Try it

1. The page opens with **Client billing API sandbox arrives 4 weeks late** ticked. Under **2. Release plan if nothing else is done**, R2 is 4 weeks late and R3 is 3 weeks late.
2. Read **3. Options for the client**. **Narrow the releases that slip** is recommended, with 3 release weeks late against 7 for keeping the scope.
3. Tick **Client asks for a supervisor dashboard in the pilot**. The change order goes from $0 to $52,000 on each option.
4. Press **Draft note**, then **Check and approve** with **Reviewed by** empty: it is not approved. Type a name and press it again: approved. Add an amount that is not in the note, such as $12,345, and press it once more: it is refused.
5. Under **5. Release readiness**, press **Check readiness**. The release is not ready, for four reasons. Fill in **Launch decision owner**, set **Tests passed (%)** to 97 and **Open critical defects** to 0, tick **Rollback rehearsed**, and press it again: Go.

## What it does

| Part | What it does |
|---|---|
| What changed this week | Four possible changes to tick, alone or together |
| Release plan | Committed and forecast dates, with build and test weeks as bars |
| Options for the client | Three ways out with dates, estimate at completion, change order and margin. The third shows only a sentence when nothing can move |
| Decision note to the client | A drafted note, a check of its figures, and approval by name |
| Release readiness | Go or not ready, with the missing items listed |
| Download backlog (Jira CSV) | The work items for the chosen option, with release, team, estimate and blockers |

## How the AI is kept honest

- **The model writes only the opening of the note.** Code writes the dates and amounts below it. An opening that states a figure in digits is thrown away, and the page says so. A number in words, such as "nine weeks", or joined to capital letters, such as "USD52000", still gets through.
- **An opening that plays down a delay is rejected.** Phrases such as "no change" or "on track" are refused while a release is late. The check knows a short list of phrases, so other wording can pass.
- **The note is checked again at approval.** A figure in digits that is not among the facts behind the drafted note blocks it, and so does a release date that appears nowhere in the note. A figure in words passes. The check does not see a real figure used in the wrong place.
- **Without a model, the note still works.** If no model is set up, or it fails, a fixed template is used and the page names the reason.

![A drafted client note refused because of an invented figure](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-change-options-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> F[FastAPI app]
  F --> P[Weekly schedule, money and options]
  F --> R[Readiness check]
  P --> N[Note template]
  N <-->|opening only| G[Optional model gateway]
  N --> C[Figure check] --> H[Approval by name]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with an inline script |
| Data | A set plan in `src/changedesk/plan.py`, no database |
| Model | Optional, through the gateway in `LLM_GATEWAY_URL` |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/release-change-options-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
uvicorn changedesk.app:app --port 8080   # http://localhost:8080
```

## Technical details

- **Schedule:** each team has a fixed number of hours a week. Work waits for the items it depends on, and releases take the one test environment in turn. Dates move in whole weeks.
- **Recommendation:** the option with the fewest release weeks late, then the higher profit. It does not weigh what the client values most.
- **Model:** the gateway must accept a chat request at `/v1/chat/completions` without a key or model name. It receives the change, the option, its effect on users, the names of late releases and whether the client pays more. Week counts are cut from the change, but not from the effect on users: for **Add a contractor** it reads "40 hours a week after 2 weeks".
- **Privacy:** a hash of the visitor's address goes to the gateway as a visitor id. Nothing is stored, and the note is not sent to a client.
- **Tests:** the schedule, the shared environment, the money, the note checks, readiness and the export.
- **Not included:** sign-in, saving, a live Jira connection, and editing the backlog.
